import json, math, re, sys, unicodedata
from datetime import datetime, timedelta, timezone
sys.path.insert(0, "/home/user/sistema-restaura-ao-de-docuemento/plataforma-licitacoes/busca-diaria")
from categorias_ti import fixo_mensal
M = json.load(open(sys.argv[1])); R = M["reg"]
nm = lambda s: unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
agora = datetime.now(timezone.utc) - timedelta(hours=3); A = agora.strftime("%Y-%m-%dT%H:%M")
def nota(r):
    s = min(40, max(0, 10 * math.log10(r["v"] / 2e4))) if r["v"] else 0
    d = (datetime.fromisoformat(r["fe"]) - agora.replace(tzinfo=None)).total_seconds() / 864e2
    s += 15 if 5 <= d <= 30 else 8 if d >= 3 else 0
    k = r["km"] if isinstance(r["km"], int) else 9999
    s += 20 if k <= 300 else 12 if k <= 600 else 6 if k <= 1000 else 0
    s += 15 if set(r["m"]) & {"UST", "PF", "Sprint"} else 0
    s += 10 if r["cat"] == "Digitalização/GED" else 8 if r["cat"] in ("Desenvolvimento", "UST/PF") else 0
    return round(s)
def mensal(r):
    its = [{"descricao": i[2], "quantidade": i[0], "unidadeMedida": i[1], "valorUnitarioEstimado": i[3], "valorTotal": i[4]} for i in r["it"]]
    try: return bool(fixo_mensal(r["obj"], its))
    except Exception: return False
CAT = [("01-Digitalizacao", lambda r, o: r["cat"] in ("Digitalização/GED", "Microfilme") and re.search(r"digitaliz|microfilm", o)),
       ("02-GED", lambda r, o: re.search(r"\bged\b|gestao eletronica de documentos|gerenciamento eletronico|processo digital|papel zero", o)),
       ("03-Gestao-documental", lambda r, o: re.search(r"gestao documental|gestao de documentos|arquivistic|tratamento documental|organizacao (do|de) (acervo|arquivo)", o)),
       ("04-UST", lambda r, o: "UST" in r["m"]),
       ("05-PF-ponto-de-funcao", lambda r, o: "PF" in r["m"]),
       ("06-Desenvolvimento-software", lambda r, o: r["cat"] in ("Desenvolvimento", "UST/PF") or re.search(r"desenvolvimento de (software|sistemas?)|fabrica de software", o)),
       ("07-Sustentacao", lambda r, o: re.search(r"sustentacao", o)),
       ("08-Manutencao-sistemas", lambda r, o: re.search(r"manutenc[a-z]* (corretiva|evolutiva|adaptativa|de (software|sistemas?))|manutencao e suporte|suporte e manutencao", o)),
       ("09-Fixo-mensal-TI", lambda r, o: mensal(r))]
ab = {c: r for c, r in R.items() if r["fe"] > A and r["cat"] != "Pesquisa digital"}
sel = []; vis = set()
for nome, f in CAT:
    L = sorted([c for c, r in ab.items() if f(r, nm(r["obj"]))], key=lambda c: -nota(ab[c]))
    ded = []
    for c in L:
        k = (ab[c]["uf"], ab[c]["mun"], ab[c]["v"])
        if ab[c]["v"] and k in [(ab[x]["uf"], ab[x]["mun"], ab[x]["v"]) for x in ded]: continue
        ded.append(c)
    top = ded[:5]
    print(nome, len(L), "->", [(ab[c]["mun"], round(ab[c]["v"] / 1e6, 2), nota(ab[c])) for c in top])
    for c in top: sel.append([nome, c, nota(ab[c])])
json.dump({"sel": sel, "reg": {c: ab[c] for _, c, _ in sel}}, open(sys.argv[2], "w"), ensure_ascii=False)
print(len({c for _, c, _ in sel}), "licitações únicas")
