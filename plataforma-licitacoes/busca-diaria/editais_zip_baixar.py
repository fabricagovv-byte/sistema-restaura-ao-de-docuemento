import json, os, re, sys, unicodedata, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor
SEL, OUT = sys.argv[1], sys.argv[2]
J = json.load(open(SEL)); R = J["reg"]
slug = lambda s: re.sub(r"[^A-Za-z0-9]+", "-", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()).strip("-")[:60]
primeiro = {}
for cat, c, n in J["sel"]: primeiro.setdefault(c, cat)
def get(u, binario=False):
    for _ in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=120) as f: return f.read() if binario else json.load(f)
        except Exception: pass
def um(c):
    r = R[c]; cnpj, ano, seq = r["lp"].split("/editais/")[1].split("/")
    pasta = os.path.join(OUT, primeiro[c], f"{slug(r['mun'])}-{r['uf']}-{slug(r['org'])[:30]}-{ano}-{seq}"); os.makedirs(pasta, exist_ok=True)
    arqs = get(f"https://pncp.gov.br/api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{seq}/arquivos") or []
    pref = [a for a in arqs if re.search(r"edital|termo de refer|\btr\b|projeto b|anexo i\b|aviso", urllib.parse.unquote(a.get("titulo") or ""), re.I)]
    alvo = pref or arqs[:4]
    ok = []
    for a in alvo:
        t = urllib.parse.unquote(a.get("titulo") or "documento")
        b = get(a.get("url"), True)
        if not b or len(b) > 40e6: continue
        ext = ".pdf" if b[:4] == b"%PDF" else ".zip" if b[:2] == b"PK" else ".bin"
        nome = slug(re.sub(r"\.(pdf|zip|rar|docx?)$", "", t, flags=re.I)) or "documento"
        open(os.path.join(pasta, nome + ext), "wb").write(b); ok.append([t, a.get("url"), len(b)])
    return c, pasta, ok, len(arqs)
res = list(ThreadPoolExecutor(6).map(um, list(primeiro)))
json.dump([[c, p, ok, n] for c, p, ok, n in res], open(os.path.join(OUT, "..", "baixados.json"), "w"), ensure_ascii=False)
for c, p, ok, n in res: print(R[c]["mun"], "|", len(ok), "de", n, "arquivos |", round(sum(x[2] for x in ok) / 1e6, 1), "MB")
