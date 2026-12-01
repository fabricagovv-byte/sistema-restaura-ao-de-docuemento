"""Calendário das melhores licitações (maior valor) de cada categoria: PDF (meses em grade + agenda dia a dia com QR),
agenda .ics (prazo de cada uma, com alerta 1 dia e 2 h antes) e texto de WhatsApp.
Uso: python3 calendario_pdf.py PASTA_DO_DIA AAAA-MM-DD [N_por_categoria=8]
PASTA_DO_DIA: geral.json, mensal.json e cache.json (do fechar_pdfs.sh); recursos (logo) em docs/pesquisas/2026-11-30_digitalizacao-pdf/recursos."""
import base64, calendar, html, json, os, sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import segno

D, DIA = sys.argv[1:3]; N = int(sys.argv[3]) if len(sys.argv) > 3 else 8
AQUI = os.path.dirname(os.path.abspath(__file__))
REC = os.path.join(AQUI, "..", "docs", "pesquisas", "2026-11-30_digitalizacao-pdf", "recursos")
OUT = os.path.join(D, "entrega"); os.makedirs(OUT, exist_ok=True)
hoje = datetime.strptime(DIA, "%Y-%m-%d")
agora = max(hoje, (datetime.now(timezone.utc) - timedelta(hours=3)).replace(tzinfo=None))  # o que já fechou hoje sai
C = json.load(open(os.path.join(D, "cache.json")))
G = json.load(open(os.path.join(D, "geral.json"))); M = json.load(open(os.path.join(D, "mensal.json")))
CATS = [("doc", "Digitalização e GED", "#1BA4E0"), ("ust", "UST e ponto de função", "#F7941D"), ("dev", "Desenvolvimento · sprint", "#E91E78"),
        ("sus", "Manutenção e sustentação", "#8E44AD"), ("tic", "Serviços técnicos de TI", "#E53935"), ("mensal", "Fixo mensal de TI", "#0E9F6E")]
NOME = {k: n for k, n, _ in CATS}; COR = {k: c for k, _, c in CATS}
e = lambda s: html.escape(str(s or ""))  # noqa: E731
SEM = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]; SEMC = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]
MES = ["", "janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]


def mi(v):
    if not v:
        return "sigiloso"
    return f"R$ {v/1e6:.1f} mi".replace(".", ",") if v >= 1e6 else f"R$ {v/1e3:.0f} mil"


def br(v):
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


# ---- as melhores de cada categoria (maior valor; fixo mensal = maior valor por mês)
SEL, vistos = [], set()
for k, _, _ in CATS:
    base = M if k == "mensal" else [x for x in G if x["cat"] == k]
    chave = (lambda x: -(x.get("mensal") or 0)) if k == "mensal" else (lambda x: -(x["v"] or 0))
    piso = (lambda x: (x.get("mensal") or 0) >= 20000) if k == "mensal" else (lambda x: (x["v"] or 0) >= 300000)  # só as de maior valor
    for x in sorted([x for x in base if datetime.fromisoformat(x["fim"]) > agora and piso(x)], key=chave)[:N]:
        if x["c"] in vistos:
            continue
        vistos.add(x["c"]); y = dict(x); y["k"] = k; y["f"] = datetime.fromisoformat(x["fim"])
        y["lo"] = ((C.get(x["c"]) or [{}])[0] or {}).get("linkSistemaOrigem") or ""
        SEL.append(y)
SEL.sort(key=lambda x: x["f"])
por_dia = defaultdict(list)
for x in SEL:
    por_dia[x["f"].date()].append(x)


def qr(url):
    return segno.make(url, error="q").png_data_uri(scale=4, border=4, dark="#000000", light="#FFFFFF")


LOGO = "data:image/png;base64," + base64.b64encode(open(os.path.join(REC, "logo.png"), "rb").read()).decode()

# ---- grade dos meses
meses = sorted({(x["f"].year, x["f"].month) for x in SEL})
grades = []
for a, m in meses:
    cal = calendar.Calendar(0).monthdatescalendar(a, m)
    linhas = ""
    for sem in cal:
        cels = ""
        for d in sem:
            its = por_dia.get(d, []) if d.month == m else []
            fora = " fora" if d.month != m else ""
            hj = " hoje" if d == hoje.date() else ""
            chips = "".join(f'<span class="chip" style="--c:{COR[x["k"]]}">{x["f"]:%H:%M} {e(x["mun"][:14])}<b>{mi(x.get("mensal") or x["v"]) + ("/mês" if x["k"] == "mensal" else "")}</b></span>' for x in its[:5])
            mais = f'<span class="mais">+{len(its) - 5}</span>' if len(its) > 5 else ""
            cels += f'<td class="d{fora}{hj}"><p class="n">{d.day}</p>{chips}{mais}</td>'
        linhas += f"<tr>{cels}</tr>"
    tot = sum(1 for x in SEL if (x["f"].year, x["f"].month) == (a, m))
    grades.append(f'''<section class="pag paisagem"><div class="topo"><img src="{LOGO}" alt="DigitalGov"><span>CALENDÁRIO · {MES[m].upper()} {a}</span></div>
<h2>{MES[m].capitalize()} <span>{a}</span><small>{tot} prazos de proposta</small></h2>
<table class="mes"><thead><tr>{"".join(f"<th>{s}</th>" for s in SEMC)}</tr></thead><tbody>{linhas}</tbody></table>
<div class="leg">{"".join(f'<span><i style="background:{c}"></i>{e(n)}</span>' for k, n, c in CATS if any(x["k"] == k for x in SEL))}<span>· horário = fim do prazo de proposta (Brasília)</span></div></section>''')

# ---- agenda dia a dia
ag = ""
for d in sorted(por_dia):
    xs = por_dia[d]; falta = (d - hoje.date()).days
    rot = "HOJE" if falta == 0 else "AMANHÃ" if falta == 1 else f"em {falta} dias"
    linhas = ""
    for x in xs:
        val = f'{br(x["mensal"])}/mês' + (f' × {int(x["meses"])}' if x.get("meses") else "") if x["k"] == "mensal" else (br(x["v"]) if x["v"] else "sigiloso")
        linhas += f'''<div class="ev" style="--c:{COR[x["k"]]}"><p class="hr">{x["f"]:%H:%M}</p><div class="tx"><p class="ti"><b>{e(x["mun"])}/{e(x["uf"])}</b> <span class="cat">{e(NOME[x["k"]])}</span>{"".join(f'<span class="met">{e(m_)}</span>' for m_ in x.get("met") or [])}</p>
<p class="org">{e(x["org"].title()[:90])}</p><p class="ob">{e(x["obj"][:170])}</p><p class="ln">{e(x["lp"].replace("https://", ""))}{f' · 📍 {x["km"]} km de Alvorada' if x.get("km") is not None else ""}</p></div>
<p class="vl">{val}</p><img class="q" src="{qr(x["lp"])}" alt="QR"></div>'''
    ag += f'<div class="dia"><p class="dt"><b>{SEMC[d.weekday()]}, {d:%d/%m/%Y}</b> <span class="{"urg" if falta <= 3 else ""}">{rot}</span></p>{linhas}</div>'

css = """@page { size: A4; margin: 10mm 12mm; } @page paisagem { size: A4 landscape; margin: 8mm 10mm; }
* { box-sizing: border-box; } body { margin: 0; font-family: 'Poppins', Arial, sans-serif; color: #26314F; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
.pag { break-after: page; } .paisagem { page: paisagem; } .topo { display: flex; justify-content: space-between; align-items: center; border-bottom: 0.6mm solid #26314F; padding-bottom: 2mm; }
.topo img { height: 9mm; } .topo span { font: 600 8pt 'JetBrains Mono', monospace; letter-spacing: .12em; color: #5A6380; }
h1 { font: 400 40pt/0.95 'Anton', Impact, sans-serif; text-transform: uppercase; margin: 8mm 0 2mm; } h1 span { color: #1BA4E0; display: block; }
h2 { font: 400 24pt/1 'Anton', Impact, sans-serif; text-transform: uppercase; margin: 3mm 0; } h2 span { color: #1BA4E0; } h2 small { font: 500 9pt Poppins; color: #5A6380; margin-left: 4mm; text-transform: none; }
.sub { font-size: 10pt; color: #5A6380; margin: 0 0 4mm; }
table.mes { width: 100%; border-collapse: collapse; table-layout: fixed; } .mes th { font: 600 7.5pt 'JetBrains Mono', monospace; text-transform: uppercase; color: #5A6380; padding: 1mm; border-bottom: 0.4mm solid #26314F; text-align: left; }
.mes td { border: 0.25mm solid #D5DAE6; height: 27mm; vertical-align: top; padding: 1mm; overflow: hidden; } .mes td.fora { background: #F6F7FA; color: #B5BBC9; } .mes td.hoje { outline: 0.6mm solid #E53935; outline-offset: -0.6mm; }
.mes .n { margin: 0 0 .6mm; font: 700 8pt Poppins; } .chip { display: block; font-size: 6.3pt; line-height: 1.25; border-left: 1.2mm solid var(--c); padding: .2mm 1mm; margin-bottom: .5mm; background: #fff; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.chip b { margin-left: 1mm; } .mais { font-size: 6.5pt; color: #5A6380; } .leg { margin-top: 2mm; font-size: 7.5pt; display: flex; flex-wrap: wrap; gap: 4mm; color: #5A6380; } .leg i { display: inline-block; width: 3mm; height: 3mm; margin-right: 1mm; vertical-align: -0.3mm; }
.dia { break-inside: avoid-page; margin-bottom: 3mm; } .dt { margin: 3mm 0 1mm; font-size: 10.5pt; border-bottom: 0.3mm solid #26314F; padding-bottom: .8mm; } .dt span { font-size: 8pt; color: #5A6380; margin-left: 2mm; } .dt span.urg { color: #E53935; font-weight: 700; }
.ev { display: grid; grid-template-columns: 13mm minmax(0,1fr) 34mm 17mm; gap: 2.5mm; align-items: center; border-left: 1.3mm solid var(--c); border-bottom: 0.25mm solid #E1E5EE; padding: 1.4mm 0 1.4mm 2mm; break-inside: avoid; }
.hr { margin: 0; font: 400 13pt 'Anton', Impact, sans-serif; } .ti { margin: 0; font-size: 9pt; } .cat { font-size: 7pt; color: var(--c); font-weight: 700; margin-left: 1mm; } .met { font-size: 6.5pt; border: 0.25mm solid #26314F; border-radius: 1mm; padding: 0 1mm; margin-left: 1mm; font-weight: 700; }
.org { margin: .3mm 0 0; font-size: 7.5pt; color: #5A6380; } .ob { margin: .3mm 0 0; font-size: 7.5pt; } .ln { margin: .4mm 0 0; font: 500 6.5pt 'JetBrains Mono', monospace; color: #5A6380; }
.vl { margin: 0; font: 400 11pt 'Anton', Impact, sans-serif; text-align: right; } .q { width: 17mm; height: 17mm; }
.res { display: grid; grid-template-columns: repeat(3, 1fr); gap: 3mm; margin: 4mm 0; } .res div { border: 0.3mm solid #D5DAE6; border-top: 1.2mm solid var(--c); border-radius: 2mm; padding: 2mm 3mm; font-size: 8pt; } .res b { display: block; font: 400 18pt 'Anton', Impact, sans-serif; color: var(--c); }
"""
res = "".join(f'<div style="--c:{c}"><b>{sum(1 for x in SEL if x["k"] == k)}</b>{e(n)}</div>' for k, n, c in CATS if any(x["k"] == k for x in SEL))
capa = f'''<section class="pag"><div class="topo"><img src="{LOGO}" alt="DigitalGov"><span>CALENDÁRIO DE LICITAÇÕES</span></div>
<h1>Calendário<span>das melhores</span></h1><p class="sub">As {N} de maior valor de cada categoria (mínimo R$ 300 mil; fixo mensal: maior valor por mês, mínimo R$ 20 mil/mês), com o prazo de proposta. PNCP, consulta de {hoje:%d/%m/%Y}. Cada linha tem QR code do edital.</p>
<div class="res">{res}</div><h2>Agenda <span>dia a dia</span></h2>{ag}</section>'''
doc = f'''<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>Calendário de licitações</title>
<link href="https://fonts.googleapis.com/css2?family=Anton&family=JetBrains+Mono:wght@500;600&family=Poppins:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>{css}</style></head><body>{"".join(grades)}{capa}</body></html>'''
open(os.path.join(D, "calendario.html"), "w").write(doc)

# ---- agenda .ics
def ics_txt(s):
    return str(s).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


ev = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//DigitalGov//Licitacoes//PT", "CALSCALE:GREGORIAN", "X-WR-CALNAME:Licitações · melhores", "X-WR-TIMEZONE:America/Sao_Paulo"]
for x in SEL:
    ini = x["f"] - timedelta(minutes=30)
    val = f'{br(x["mensal"])}/mês' if x["k"] == "mensal" else (br(x["v"]) if x["v"] else "sigiloso")
    desc = f'{NOME[x["k"]]} · {val}\n{x["org"].title()}\n{x["obj"][:300]}\nEdital: {x["lp"]}' + (f'\nDisputa: {x["lo"]}' if x["lo"] else "")
    ev += ["BEGIN:VEVENT", f'UID:{x["c"].replace("/", "-")}@digitalgov-licitacoes', f"DTSTAMP:{hoje:%Y%m%dT%H%M%S}",
           f"DTSTART;TZID=America/Sao_Paulo:{ini:%Y%m%dT%H%M%S}", f'DTEND;TZID=America/Sao_Paulo:{x["f"]:%Y%m%dT%H%M%S}',
           f'SUMMARY:{ics_txt("Prazo proposta · " + x["mun"] + "/" + x["uf"] + " · " + val)}', f"DESCRIPTION:{ics_txt(desc)}", f'URL:{x["lp"]}',
           "BEGIN:VALARM", "TRIGGER:-P1D", "ACTION:DISPLAY", "DESCRIPTION:Prazo de proposta amanhã", "END:VALARM",
           "BEGIN:VALARM", "TRIGGER:-PT2H", "ACTION:DISPLAY", "DESCRIPTION:Prazo de proposta em 2 horas", "END:VALARM", "END:VEVENT"]
ev.append("END:VCALENDAR")
open(os.path.join(OUT, f"calendario-licitacoes-{DIA}.ics"), "w").write("\r\n".join(ev) + "\r\n")

# ---- texto WhatsApp
t = [f"*📅 CALENDÁRIO · AS MELHORES DE MAIOR VALOR · {hoje:%d/%m/%Y}*", f"{N} de cada categoria · prazo de proposta (Brasília) · ⚠️ = até 3 dias", ""]
for d in sorted(por_dia):
    falta = (d - hoje.date()).days
    t.append(f"*🗓️ {SEMC[d.weekday()]}, {d:%d/%m}*{' ⚠️' if falta <= 3 else ''}")
    for x in por_dia[d]:
        val = f'{br(x["mensal"])}/mês' if x["k"] == "mensal" else mi(x["v"])
        t.append(f'• {x["f"]:%H:%M} · *{x["mun"]}/{x["uf"]}* · {NOME[x["k"]]} · *{val}*\n  {x["lp"]}')
    t.append("")
open(os.path.join(OUT, f"calendario-whatsapp-{DIA}.txt"), "w").write("\n".join(t))
print(f"{len(SEL)} licitações em {len(por_dia)} dias · meses: {', '.join(f'{MES[m]}/{a}' for a, m in meses)}")
