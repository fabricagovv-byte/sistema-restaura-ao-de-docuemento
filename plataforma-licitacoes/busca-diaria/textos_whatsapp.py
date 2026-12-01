"""Textos de WhatsApp da busca do dia (a partir dos resumos JSON do pdf_licitacoes.py): resumo do dia com as melhores,
as 20 maiores, tecnologia (valor e quantidade, sem nuvem) e fixo mensal — todos com link do PNCP e do portal da disputa.
Uso: python3 textos_whatsapp.py PASTA_DO_DIA AAAA-MM-DD"""
import json, os, sys
from datetime import datetime

D, DIA = sys.argv[1:3]
OUT = os.path.join(D, "entrega")
C = {}
try:
    C = json.load(open(os.path.join(D, "cache.json")))
except (OSError, ValueError):
    pass
SEM = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]
NOME = {"doc": "Digitalização e GED", "ust": "UST/PF", "dev": "Desenvolvimento/sprint", "sus": "Sustentação/manutenção", "tic": "Serviços técnicos de TI", "mensal": "Fixo mensal"}
dia = datetime.strptime(DIA, "%Y-%m-%d").strftime("%d/%m/%Y")


def br(v):
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def mi(v):
    return "sigiloso/não informado" if not v else (f"R$ {v/1e6:.2f} mi".replace(".", ",") if v >= 1e6 else br(v))


def q(n):
    return f"{n:,.0f}".replace(",", ".")


def bloco(n, x, extra=""):
    d = (C.get(x["c"]) or [{}])[0] or {}
    f = datetime.fromisoformat(x["fim"]); lo = d.get("linkSistemaOrigem") or ""
    met = " · " + " · ".join(x["met"]) if x.get("met") else ""
    return (f"*{n}. {x['mun']}/{x['uf']}* · {NOME.get(x['cat'], x['cat'])}{met}\n{x['org'].title()[:70]}\n{x['obj'][:150]}{'…' if len(x['obj']) > 150 else ''}\n"
            f"💰 *{mi(x['v'])}*{' · ' + extra if extra else ''}\n📅 Fecha {SEM[f.weekday()]} {f:%d/%m %H:%M}{' ⚠️' if x['dias'] <= 3 else ''}"
            f"{' · 📍 ' + str(x['km']) + ' km de Alvorada' if x.get('km') is not None else ''}\n🔗 {x['lp']}" + (f"\n🌐 Disputa: {lo}" if lo else "") + "\n")


def carrega(n):
    try:
        return json.load(open(os.path.join(D, n)))
    except (OSError, ValueError):
        return []


G, T, M = carrega("geral.json"), carrega("tec.json"), carrega("mensal.json")
textos = {}
# 1. as 20 maiores
V = sorted(G, key=lambda x: -(x["v"] or 0))[:20]
textos["maiores"] = [f"*🏆 AS 20 MAIORES · {dia}*", f"PNCP · digitalização/GED, UST/PF, desenvolvimento, sustentação e serviços técnicos de TI · {len(G)} abertas · soma das 20: *{mi(sum(x['v'] for x in V))}*", ""] + \
    [bloco(n, x, f"{x['nit']} itens") for n, x in enumerate(V, 1)]
# 2. tecnologia sem nuvem
TV = sorted(T, key=lambda x: -(x["v"] or 0))[:20]; TQ = sorted(T, key=lambda x: -x["qmax"][0])[:20]
textos["tecnologia"] = [f"*💻 TECNOLOGIA SEM NUVEM · MAIOR VALOR E QUANTIDADE · {dia}*", f"{len(T)} abertas · UST/PF, desenvolvimento (sprint), sustentação e serviços técnicos de TI", "", "*💰 MAIOR VALOR*", ""] + \
    [bloco(n, x, f"{x['nit']} itens") for n, x in enumerate(TV, 1)] + ["━━━━━━━━━━━━━━━━", "*📦 MAIOR QUANTIDADE* (maior item do edital)", ""] + \
    [bloco(n, x, f"📦 *{q(x['qmax'][0])} {x['qmax'][1].strip().lower()[:20]}* ({x['qmax'][2][:60]})") for n, x in enumerate(TQ, 1)]
# 3. fixo mensal
MM = sorted(M, key=lambda x: -(x.get("mensal") or 0))[:30]
textos["fixo-mensal"] = [f"*📆 FIXO MENSAL DE TI · AS 30 MAIORES POR MÊS · {dia}*", f"{len(M)} abertas · locação/licença de sistema, SaaS de gestão, suporte e manutenção mensal · sem infraestrutura de nuvem", ""] + \
    [bloco(n, x, f"🗓️ *{br(x['mensal'])}/mês*{' × ' + str(int(x['meses'])) + ' meses' if x.get('meses') else ''} · {x['nit']} itens") for n, x in enumerate(MM, 1)]
# 4. resumo do dia
cont = {}
for x in G:
    cont[x["cat"]] = cont.get(x["cat"], 0) + 1
perto = sorted([x for x in G if x.get("km") is not None], key=lambda x: x["km"])[:5]
urg = sorted([x for x in G if x["dias"] <= 3], key=lambda x: -(x["v"] or 0))[:5]
textos["resumo-do-dia"] = [f"*🎯 BUSCA DO DIA · {dia}*", f"PNCP · {len(G)} licitações abertas no foco DigitalGov · " + " · ".join(f"{NOME[k]} {v}" for k, v in cont.items()), "",
                           "*🏆 TOP 5 POR VALOR*", ""] + [bloco(n, x) for n, x in enumerate(V[:5], 1)] + \
    ["*📍 MAIS PERTO DE ALVORADA DE MINAS*", ""] + [bloco(n, x) for n, x in enumerate(perto, 1)] + \
    ["*⚠️ FECHAM EM ATÉ 3 DIAS (maiores)*", ""] + [bloco(n, x) for n, x in enumerate(urg, 1)] + \
    [f"*📆 Fixo mensal:* {len(M)} abertas · maior: {MM[0]['mun']}/{MM[0]['uf']} {br(MM[0]['mensal'])}/mês" if MM else ""]
for k, t in textos.items():
    open(os.path.join(OUT, f"{k}-whatsapp.txt"), "w").write("\n".join(t))
print("textos:", ", ".join(textos))
