"""Baixa todos os arquivos publicados no PNCP (edital, TR, anexos) de cada licitação de uma planilha e monta pastas numeradas.
Uso: python3 baixar_todos.py PLANILHA.xlsx SAIDA_DIR [controles extras separados por vírgula]"""
import json, os, re, sys, unicodedata, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from openpyxl import load_workbook
X, OUT = sys.argv[1], sys.argv[2]; os.makedirs(OUT, exist_ok=True)
slug = lambda s: re.sub(r"[^A-Za-z0-9]+", "-", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()).strip("-")[:70]
L = []
for r in load_workbook(X, read_only=True).worksheets[0].iter_rows(min_row=2, values_only=True):
    L.append(dict(local=r[0], org=r[1], v=r[3], fe=r[4], lp=r[11], ld=r[12] or "", obj=r[10]))
for extra in (sys.argv[3].split(",") if len(sys.argv) > 3 else []):
    base = next(x for x in L if x["lp"].rsplit("/", 2)[0] == extra.rsplit("/", 2)[0])
    L.insert(L.index(base) + 1, dict(base, lp=extra, local=base["local"] + " (2a publicacao)"))
def get(u, binario=False):
    for _ in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=180) as f: return f.read() if binario else json.load(f)
        except Exception: pass
def um(k):
    x = L[k]; cnpj, ano, seq = x["lp"].split("/editais/")[1].split("/")
    pasta = os.path.join(OUT, f"{k+1:02d}-{slug(x['local'])}-fecha-{(x['fe'] or '').replace('/', '-')}"); os.makedirs(pasta, exist_ok=True)
    arqs = get(f"https://pncp.gov.br/api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{seq}/arquivos") or []
    ok, nomes = [], set()
    for a in arqs[:25]:
        t = urllib.parse.unquote(a.get("titulo") or "documento"); tipo = a.get("tipoDocumentoNome") or ""
        b = get(a.get("url"), True)
        if not b: ok.append([t, a.get("url"), 0, "falhou"]); continue
        if len(b) > 40e6: ok.append([t, a.get("url"), len(b), "grande demais (baixe pelo link)"]); continue
        ext = ".pdf" if b[:4] == b"%PDF" else ".zip" if b[:2] == b"PK" else ".rar" if b[:4] == b"Rar!" else ".doc" if b[:4] == b"\xd0\xcf\x11\xe0" else ".bin"
        nome = f"{a.get('sequencialDocumento', 0):02d}-{slug(tipo)}-{slug(re.sub(r'\.(pdf|zip|rar|docx?|odt)$', '', t, flags=re.I))}"[:110]
        while nome in nomes: nome += "-b"
        nomes.add(nome); open(os.path.join(pasta, nome + ext), "wb").write(b); ok.append([t, a.get("url"), len(b), "ok"])
    with open(os.path.join(pasta, "LEIA-ME.txt"), "w") as f:
        f.write(f"{x['local']} — {x['org']}\nValor estimado: {('R$ %.2f' % x['v']) if x['v'] else 'sigiloso/não informado'}\nFecha: {x['fe']}\nObjeto: {x['obj']}\n\nEdital no PNCP: {x['lp']}\nDisputa: {x['ld'] or 'ver edital'}\n\nArquivos publicados no PNCP ({len(arqs)}):\n")
        for t, u, n, st in ok: f.write(f"- {t} [{st}, {n/1e6:.1f} MB] {u}\n")
        if not arqs: f.write("- NENHUM ARQUIVO PUBLICADO NO PNCP — baixar na plataforma de disputa\n")
    return k, len(arqs), sum(1 for o in ok if o[3] == "ok"), sum(o[2] for o in ok if o[3] == "ok")
for k, n, b, tam in ThreadPoolExecutor(6).map(um, range(len(L))):
    print(f"{k+1:02d} {L[k]['local']} | {b} de {n} arquivos | {tam/1e6:.1f} MB")
