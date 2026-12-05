import json, glob, re, unicodedata, urllib.request, statistics, collections, sys
from concurrent.futures import ThreadPoolExecutor
S = sys.argv[1]
nm = lambda s: unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
C = {}
for f in glob.glob(S + "/c_*.ndjson"):
    for l in open(f):
        try: e = json.loads(l); C[e["numero_controle_pncp"]] = e
        except Exception: pass
def grupo(o):
    o = nm(o)
    if "microfilm" in o: return "micro"
    if re.search(r"digitaliz", o) and not re.search(r"mesa digitalizadora|aquisicao de (scanner|equipamento)|radiolog|raio.?x|tomograf|mamograf|digitalizador de imagem", o): return "digi"
C = {c: e for c, e in C.items() if grupo(e.get("description"))}
print(len(C), "contratos relevantes; lendo valores e fornecedores…", flush=True)
def get(e):
    for _ in range(3):
        try:
            with urllib.request.urlopen(f"https://pncp.gov.br/api/pncp/v1/orgaos/{e['orgao_cnpj']}/contratos/{e['ano']}/{e['numero_sequencial']}", timeout=40) as f: return e, json.load(f)
        except Exception: pass
    return e, {}
R = []
for e, d in ThreadPoolExecutor(12).map(get, C.values()):
    if not d: continue
    R.append({"g": grupo(d.get("objetoContrato") or e.get("description")), "org": e["orgao_nome"], "mun": e.get("municipio_nome"), "uf": e.get("uf"), "esfera": e.get("esfera_nome"),
              "forn": (d.get("nomeRazaoSocialFornecedor") or "").strip(), "cnpj": d.get("niFornecedor"), "v": d.get("valorGlobal") or 0, "ini": (d.get("dataVigenciaInicio") or "")[:10],
              "fim": (d.get("dataVigenciaFim") or "")[:10], "ass": (d.get("dataAssinatura") or "")[:10], "obj": " ".join((d.get("objetoContrato") or "").split())[:300],
              "link": f"https://pncp.gov.br/app/contratos/{e['orgao_cnpj']}/{e['ano']}/{e['numero_sequencial']}"})
out = {}
for g in ("micro", "digi"):
    L = [r for r in R if r["g"] == g and r["v"] > 0]
    vs = sorted(r["v"] for r in L)
    F = collections.defaultdict(lambda: [0, 0.0, set()])
    for r in L: f = F[(r["forn"], r["cnpj"])]; f[0] += 1; f[1] += r["v"]; f[2].add(r["uf"])
    out[g] = {"n": len(L), "total": sum(vs), "mediana": statistics.median(vs) if vs else 0, "media": statistics.mean(vs) if vs else 0, "max": max(vs) if vs else 0,
              "faixas": {k: sum(1 for v in vs if a <= v < b) for k, a, b in [("até 50 mil", 0, 5e4), ("50–200 mil", 5e4, 2e5), ("200 mil–1 mi", 2e5, 1e6), ("1–5 mi", 1e6, 5e6), ("acima de 5 mi", 5e6, 1e15)]},
              "anos": dict(sorted(collections.Counter(r["ass"][:4] for r in L if r["ass"]).items())),
              "ufs": collections.Counter(r["uf"] for r in L).most_common(12), "esferas": collections.Counter(r["esfera"] for r in L).most_common(),
              "fornecedores": [[f, c, n, round(s, 2), sorted(u)] for (f, c), (n, s, u) in sorted(F.items(), key=lambda x: -x[1][1])[:25]],
              "maiores": sorted(L, key=lambda r: -r["v"])[:15], "n_forn": len(F)}
json.dump(out, open(S + "/mercado.json", "w"), ensure_ascii=False); json.dump(R, open(S + "/contratos.json", "w"), ensure_ascii=False)
for g in out:
    o = out[g]; print(f"\n== {g}: {o['n']} contratos · total R$ {o['total']/1e6:.1f} mi · mediana R$ {o['mediana']/1e3:.0f} mil · {o['n_forn']} fornecedores · faixas {o['faixas']} · anos {o['anos']}")
    print(" UFs:", o["ufs"][:8]); print(" esferas:", o["esferas"])
    for f in o["fornecedores"][:12]: print(f"  {f[0][:45]} | {f[2]} ct | R$ {f[3]/1e6:.2f} mi | {','.join(f[4][:6])}")
    for r in o["maiores"][:6]: print(f"  > R$ {r['v']/1e6:.2f} mi | {r['org'][:40]}/{r['uf']} | {r['forn'][:35]} | {r['ass']} | {r['obj'][:90]}")
