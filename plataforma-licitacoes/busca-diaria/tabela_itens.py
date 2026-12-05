import json, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
M = json.load(open(sys.argv[1])); A = (datetime.now(timezone.utc) - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M")
ab = {c: r for c, r in M["reg"].items() if r["fe"] > A and r["cat"] != "Pesquisa digital"}
def get(u):
    for _ in range(3):
        try:
            with urllib.request.urlopen(u, timeout=60) as f: return json.load(f)
        except Exception: pass
def itens(c):
    cnpj, ano, seq = ab[c]["lp"].split("/editais/")[1].split("/"); L = []
    for p in range(1, 11):
        x = get(f"https://pncp.gov.br/api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{seq}/itens?pagina={p}&tamanhoPagina=500") or []
        L += x
        if len(x) < 500: break
    return c, [{k: i.get(k) for k in ("numeroItem", "descricao", "materialOuServicoNome", "quantidade", "unidadeMedida", "valorUnitarioEstimado", "valorTotal", "criterioJulgamentoNome", "orcamentoSigiloso")} for i in L]
I = dict(ThreadPoolExecutor(10).map(itens, ab))
json.dump({"reg": ab, "itens": I}, open(sys.argv[2], "w"), ensure_ascii=False)
print(len(ab), "licitações ·", sum(len(v) for v in I.values()), "itens")
