"""App 'só o meu foco': refaz os dados do painel deixando apenas licitações abertas do foco DigitalGov
(digitalização/GED, UST/PF, desenvolvimento/sprint, sustentação, serviços técnicos de TI, fixo mensal) e acrescenta as do dia.
Uso: python3 foco_dados.py painel_dados_base.json PASTA_DO_DIA saida_painel_dados.json saida_todas_foco.json
  painel_dados_base.json: dados do painel (exportar_painel.py ou extraídos da versão publicada)
  PASTA_DO_DIA: geral.json, mensal.json, cache.json (fechar_pdfs.sh) e todas.json (todas_abertas.py)"""
import json, os, sys, zlib
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "busca-diaria"))
from categorias_ti import categoria, fixo_mensal  # noqa: E402

base, D_DIA, saida, saida_todas = sys.argv[1:5]
agora = (datetime.now(timezone.utc) - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M")
D = json.load(open(base)); D.pop("todas", None)
G = json.load(open(os.path.join(D_DIA, "geral.json"))); M = json.load(open(os.path.join(D_DIA, "mensal.json")))
C = json.load(open(os.path.join(D_DIA, "cache.json")))
MAPA = {"doc": ("digitalizacao", "documental", ["digitalizacao", "ged"]), "ust": ("desenvolvimento", "software", ["desenvolvimento", "remun_ust"]),
        "dev": ("desenvolvimento", "software", ["desenvolvimento", "fabrica_software"]), "sus": ("sustentacao", "software", ["sustentacao", "manutencao_software"]),
        "tic": ("suporte", "servicos_ti", ["suporte"]), "mensal": ("sistemas_gestao", "software", ["sistemas_gestao", "ti_mensal", "remun_fixo_mensal"])}

# 1. o que já estava no painel: fica só o que está aberto e é do foco
ficam = []
for x in D["itens"]:
    if not x.get("enc") or x["enc"] <= agora:
        continue
    its = x.get("it") if isinstance(x.get("it"), list) else []
    txt = " ".join(str(i[1]) for i in its if len(i) > 1)
    dicts = [{"descricao": i[1], "quantidade": i[2], "unidadeMedida": i[3], "valorUnitarioEstimado": i[4], "valorTotal": i[5] if len(i) > 5 else None} for i in its if len(i) > 4]
    if categoria(x.get("obj") or "", txt) or fixo_mensal(x.get("obj") or "", dicts):
        ficam.append(x)
ja = {x.get("ctl") for x in ficam}

# 2. as do dia (PNCP de hoje) que ainda não estavam
novos = []
for y in G + [m for m in M if m["c"] not in {g["c"] for g in G}]:
    if y["c"] in ja or y["fim"] <= agora:
        continue
    d, its = (C.get(y["c"]) or [{}, []])
    d = d or {}
    cp, g, cs = MAPA[y["cat"]]
    if y.get("mensal"):
        cs = cs + ["remun_fixo_mensal"]
    novos.append({"ms": "servico", "ib": "", "vol": {}, "volt": [], "gv": [], "id": -(zlib.crc32(y["c"].encode()) % 10**9), "o": y["org"], "un": (d.get("unidadeOrgao") or {}).get("nomeUnidade") or "",
                  "uf": y["uf"], "m": y["mun"], "obj": y["obj"], "inf": None, "v": y["v"] or None, "pub": (d.get("dataPublicacaoPncp") or y.get("ini") or "")[:16],
                  "ab": (y.get("ini") or "")[:16], "enc": y["fim"][:16], "mod": y["mod"], "md": d.get("modoDisputaNome") or "", "sit": "Divulgada no PNCP", "srp": bool(y.get("srp")),
                  "n": d.get("numeroCompra") or "", "proc": d.get("processo") or "", "amp": "", "pncp": y["lp"], "orig": d.get("linkSistemaOrigem"), "pe": None,
                  "plat": d.get("usuarioNome") or "", "c": cs, "a": 85, "cp": cp, "g": g, "ctl": y["c"],
                  "it": [[i.get("numeroItem"), " ".join((i.get("descricao") or "").split())[:300], i.get("quantidade"), i.get("unidadeMedida"), i.get("valorUnitarioEstimado"), i.get("valorTotal"), None] for i in (its or [])[:200]],
                  "nit": len(its or []), "doc": []})
D["itens"] = ficam + novos
D["relevantes"] = len(D["itens"]); D["abertas"] = len(D["itens"])
D["gerado"] = datetime.now().strftime("%d/%m/%Y") + " · só o seu foco"
json.dump(D, open(saida, "w"), ensure_ascii=False)
# 3. lista do Brasil (aba 'Brasil') só com o foco
focos = {x["c"] for x in G} | {x["c"] for x in M} | {x.get("ctl") for x in ficam}
T = json.load(open(os.path.join(D_DIA, "todas.json")))
T["registros"] = [r for r in T["registros"] if r[0] in focos]
json.dump(T, open(saida_todas, "w"), ensure_ascii=False)
sete = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")
print(f"painel: {len(ficam)} do painel anterior + {len(novos)} do dia = {len(D['itens'])} licitações do foco; "
      f"{sum(1 for x in D['itens'] if (x.get('pub') or '') >= sete)} novas (7 dias) · Brasil: {len(T['registros'])} registros do foco")
