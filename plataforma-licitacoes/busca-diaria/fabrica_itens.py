"""Lê itens e dados da compra (objeto completo, SRP, portal) de cada candidata de fábrica de software, com cache.
Uso: python3 fab_itens.py fab/cand.json fab/cache.json"""
import json, re, sys, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor

L = json.load(open(sys.argv[1])); CF = sys.argv[2]
try:
    C = json.load(open(CF))
except (OSError, ValueError):
    C = {}
for f in ("d29/mensagens-palavras/api.json", "d27/por-categoria.api.json"):  # dados da compra já lidos
    try:
        for k, v in json.load(open(f)).items():
            C.setdefault("api:" + k, v)
    except (OSError, ValueError):
        pass


def get(u):
    for _ in range(3):
        try:
            return json.load(urllib.request.urlopen(u, timeout=60))
        except urllib.error.HTTPError as e:
            if e.code in (404, 204):
                return []
        except Exception:
            pass
    return None


def ler(x):
    c = x["c"]; m = re.match(r"(\d{14})-\d-0*(\d+)/(\d{4})", c); k = f"{m.group(1)}/{m.group(3)}/{m.group(2)}"
    base = f"https://pncp.gov.br/api/pncp/v1/orgaos/{k.split('/')[0]}/compras/{m.group(3)}/{m.group(2)}"
    it = C.get("it:" + c)
    if it is None:
        it = []
        for pg in range(1, 5):
            r = get(f"{base}/itens?pagina={pg}&tamanhoPagina=500")
            if r is None:
                it = None; break
            it += [[i.get("numeroItem"), i.get("descricao"), i.get("quantidade"), i.get("unidadeMedida"), i.get("valorUnitarioEstimado"), i.get("valorTotal"), i.get("orcamentoSigiloso"), i.get("informacaoComplementar")] for i in r]
            if len(r) < 500:
                break
    api = C.get("api:" + k)
    if not api:
        api = get(f"https://pncp.gov.br/api/consulta/v1/orgaos/{m.group(1)}/compras/{m.group(3)}/{m.group(2)}") or {}
    return c, k, it, api


with ThreadPoolExecutor(10) as ex:
    for n, (c, k, it, api) in enumerate(ex.map(ler, L), 1):
        if it is not None:
            C["it:" + c] = it
        if api:
            C["api:" + k] = api
        if n % 100 == 0:
            json.dump(C, open(CF, "w"), ensure_ascii=False); print(n, flush=True)
json.dump(C, open(CF, "w"), ensure_ascii=False)
print("itens lidos", sum(1 for x in L if C.get("it:" + x["c"]) is not None), "de", len(L))
