import json, re, sys, unicodedata, urllib.request
from concurrent.futures import ThreadPoolExecutor
nm = lambda s: unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
d = {"campos": json.load(open(sys.argv[1]))["campos"]}
C = json.load(open(sys.argv[2]))
def get(u):
    for _ in range(3):
        try:
            with urllib.request.urlopen(u, timeout=60) as f: return json.load(f)
        except Exception: pass
def itens(r):
    m = re.match(r"(\d{14})-\d-0*(\d+)/(\d{4})", r[0])
    if not m: return r[0], []
    cnpj, seq, ano = m.groups(); L = []
    for p in range(1, 5):
        x = get(f"https://pncp.gov.br/api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{seq}/itens?pagina={p}&tamanhoPagina=500") or []
        L += x
        if len(x) < 500: break
    return r[0], [[i.get("numeroItem"), " ".join((i.get("descricao") or "").split())[:400], i.get("unidadeMedida"), i.get("quantidade"), i.get("valorUnitarioEstimado"), i.get("valorTotal")] for i in L]
I = dict(ThreadPoolExecutor(12).map(itens, C))
json.dump({"campos": d["campos"], "reg": {r[0]: r for r in C}, "itens": I}, open(sys.argv[3], "w"), ensure_ascii=False)
print(len(C), "licitações ·", sum(len(v) for v in I.values()), "itens")
