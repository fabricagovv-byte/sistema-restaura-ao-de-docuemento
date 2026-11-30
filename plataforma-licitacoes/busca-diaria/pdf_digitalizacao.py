"""PDF 'Licitações Abertas' (modelo DigitalGov) só de DIGITALIZAÇÃO / gestão documental, com itens de cada edital,
QR code para abrir cada uma, dia que abre e fecha e distância até uma cidade-base (padrão: Alvorada de Minas/MG).
Seleção = a mesma da planilha de digitalização (planilha_digitalizacao.py): busca do dia + lista completa + API do PNCP.
Uso: python3 pdf_digitalizacao.py todas.json doc_dir saida.html recursos_dir [cidade UF]
     (depois: node html_para_pdf.js saida.html saida.pdf)
recursos_dir: logo.png e brasoes/<cidade>-<uf>.png (opcional)."""
import base64, csv, html, math, os, re, sys, unicodedata
from collections import Counter
from datetime import datetime, timedelta

import segno

AQUI = os.path.dirname(os.path.abspath(__file__))
todas, doc_dir, saida, rec = sys.argv[1:5]
BASE_NOME, BASE_UF = (sys.argv[5], sys.argv[6]) if len(sys.argv) > 6 else ("Alvorada de Minas", "MG")

# ---- mesma seleção da planilha (executa a parte 1 e 2 dela)
src = open(os.path.join(AQUI, "planilha_digitalizacao.py")).read()
src = src[: src.index("\ndef dias(")]
argv0 = sys.argv
sys.argv = ["planilha", todas, doc_dir, saida + ".xlsx"]
G = {"__name__": "planilha"}
exec(compile(src, "planilha_digitalizacao.py", "exec"), G)
sys.argv = argv0
L, agora = G["L"], G["agora"].replace(tzinfo=None)

# ---- distância (IBGE)
semac = lambda s: unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()  # noqa: E731
slug = lambda s: re.sub(r"[^a-z0-9]+", "-", semac(s)).strip("-")  # noqa: E731
UFC = {"11": "RO", "12": "AC", "13": "AM", "14": "RR", "15": "PA", "16": "AP", "17": "TO", "21": "MA", "22": "PI", "23": "CE", "24": "RN", "25": "PB", "26": "PE", "27": "AL", "28": "SE",
       "29": "BA", "31": "MG", "32": "ES", "33": "RJ", "35": "SP", "41": "PR", "42": "SC", "43": "RS", "50": "MS", "51": "MT", "52": "GO", "53": "DF"}
GEO = {}
for r in csv.DictReader(open(os.path.join(AQUI, "..", "painel-estatico", "geo", "municipios.csv"), encoding="utf-8")):
    GEO[(slug(r["nome"]), UFC.get(r["codigo_uf"]))] = (float(r["latitude"]), float(r["longitude"]))
BASE = GEO[(slug(BASE_NOME), BASE_UF)]


def km(a, b):
    p = math.pi / 180
    d = 0.5 - math.cos((b[0] - a[0]) * p) / 2 + math.cos(a[0] * p) * math.cos(b[0] * p) * (1 - math.cos((b[1] - a[1]) * p)) / 2
    return 12742 * math.asin(math.sqrt(d))


for x in L:
    g = GEO.get((slug(x["mun"]), x["uf"]))
    x["km"] = round(km(BASE, g)) if g else None
    x["f"] = datetime.fromisoformat(x["fim"]); x["i"] = datetime.fromisoformat(x["ini"]) if x["ini"] else None
    x["dias"] = (x["f"].date() - agora.date()).days

L.sort(key=lambda x: (x["f"], -(x["v"] or 0)))

# ---- recursos
def data_uri(path, mime="image/png"):
    return f"data:{mime};base64," + base64.b64encode(open(path, "rb").read()).decode()


LOGO = data_uri(os.path.join(rec, "logo.png"))
BRASOES = {f[:-4]: os.path.join(rec, "brasoes", f) for f in os.listdir(os.path.join(rec, "brasoes"))} if os.path.isdir(os.path.join(rec, "brasoes")) else {}
e = lambda s: html.escape(str(s or ""))  # noqa: E731
SEM = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]


def brl(v, curto=False):
    if not v:
        return "Sigiloso ou não informado"
    if curto and v >= 1e6:
        return f"R$ {v/1e6:,.2f} mi".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def num(q):
    return f"{q:,.2f}".rstrip("0").rstrip(".").replace(",", "X").replace(".", ",").replace("X", ".") if q % 1 else f"{q:,.0f}".replace(",", ".")


UN = [(r"ponto de fun|^pf\b", "PF"), (r"\bust\b|servico tecnico", "UST"), (r"^unidade|^und?\b|^un\b", "un"), (r"^milheiro|^mil\b", "milheiro"), (r"^p[aá]gina|^pag", "pág"), (r"^caixa|^cx", "cx"), (r"metro linear|^ml\b", "m linear"),
      (r"^hora|^h\b", "h"), (r"^m[eê]s|^meses", "mês"), (r"^servi[cç]o|^serv", "serv"), (r"^metro c[uú]bico|^m3", "m³"), (r"^metro quadrado|^m2", "m²"), (r"^lote", "lote"), (r"^ano", "ano")]


def un(u):
    u = (u or "").strip(); s_ = semac(u)
    for rx, c in UN:
        if re.search(rx, s_):
            return c
    return u[:10].lower()


def qr(url):
    # PNG nítido, preto no branco e com a margem branca obrigatória (4 módulos) — sem ela a câmera não lê
    return f'<img src="{segno.make(url, error="q").png_data_uri(scale=10, border=4, dark="#000000", light="#FFFFFF")}" alt="QR code do edital">'


def card(x, n):
    b = BRASOES.get(f"{slug(x['mun'])}-{x['uf'].lower()}")
    escudo = f'<img class="brasao" src="{data_uri(b)}" alt="">' if b else f'<div class="sem-brasao">{e(x["uf"])}</div>'
    qrbox = f'<div class="qr"><div class="qr-img">{qr(x["lp"])}</div><p>aponte a câmera<br>e abra o edital</p></div>'
    urg = "urg" if x["dias"] <= 7 else ""
    falta = "hoje" if x["dias"] <= 0 else "amanhã" if x["dias"] == 1 else f"faltam {x['dias']} dias"
    abre = f'{x["i"]:%d/%m} <small>{SEM[x["i"].weekday()]} · {x["i"]:%H:%M}</small>' if x["i"] else "não informado"
    its = x["itens"] or []
    linhas = []
    for i in its[:5]:
        d = " ".join((i.get("descricao") or "").split())
        q = i.get("quantidade") or 0; u = (i.get("unidadeMedida") or "").strip()
        vu = i.get("valorUnitarioEstimado"); sig = i.get("orcamentoSigiloso")
        preco = " · sigiloso" if sig else (f" × {brl(vu)}" if vu else "")
        linhas.append(f'<li><b>{e(i.get("numeroItem"))}</b><span class="d" title="{e(d)}">{e(d[:140])}</span><span class="q">{num(q)} {e(un(u))}<i>{preco}</i></span></li>')
    resto = f'<li class="mais">+ {len(its) - 5} itens no edital (abra pelo QR code)</li>' if len(its) > 5 else ""
    tags = f'<span class="tag t-doc">Digitalização de documentos</span><span class="tag">{e(x["mod"])}{" · registro de preço" if x["srp"] == "Sim" else ""}</span>'
    dist = f'{x["km"]:,} km'.replace(",", ".") if x["km"] is not None else "—"
    return f'''<article class="card">
  <div class="c-esq">{escudo}<span class="uf">{e(x["uf"])}</span>{qrbox}</div>
  <div class="c-meio">
    <div class="tags">{tags}</div>
    <h3>{e(x["mun"])} <span>· {e(x["uf"])}</span></h3>
    <p class="org">{e(x["org"].title())}{(" · " + e(x["esf"])) if x["esf"] else ""}</p>
    <p class="obj">{e(x["obj"][:300])}</p>
    {f'<p class="vol">📦 Volume lido no edital: <b>{e(x["vol"])}</b></p>' if x["vol"] else ""}
    <div class="itens"><p class="rot">ITENS DO EDITAL ({len(its)})</p><ul>{"".join(linhas) or '<li class="mais">Itens não publicados no PNCP — ver edital</li>'}{resto}</ul></div>
    <p class="link">{e(x["lp"].replace("https://", ""))}</p>
  </div>
  <div class="c-dir">
    <p class="rot">VALOR ESTIMADO</p><p class="valor {"sig" if not x["v"] else "longo" if len(brl(x["v"])) > 13 else ""}">{brl(x["v"])}</p>
    <div class="datas">
      <div class="d-ab"><p class="rot">ABRE</p><p class="abre">{abre}</p></div>
      <div class="d-fe"><p class="rot">FECHA (PROPOSTA)</p><p class="fecha {urg}">{x["f"]:%d/%m} <small>{SEM[x["f"].weekday()]}</small></p><p class="ate">até {x["f"]:%H:%M} · {falta}</p></div>
    </div>
    <p class="rot">DISTÂNCIA</p><p class="km">📍 {dist}</p><p class="ate">de {e(BASE_NOME)}/{e(BASE_UF)} (linha reta)</p>
  </div>
</article>'''


# ---- resumo
tot = sum(x["v"] or 0 for x in L)
ufs = Counter(x["uf"] for x in L).most_common(10)
seman = Counter((x["f"].date() - timedelta(days=x["f"].weekday())) for x in L)
mx = max(seman.values()) if seman else 1
perto = sorted([x for x in L if x["km"] is not None], key=lambda x: x["km"])[:6]
maior = max(L, key=lambda x: x["v"] or 0) if L else None
nit = sum(len(x["itens"] or []) for x in L)
ate7 = sum(1 for x in L if x["dias"] <= 7)
barras = "".join(f'<div class="bar"><span>Semana de {s:%d/%m}</span><i><b style="width:{100*q/mx:.0f}%"></b></i><em>{q}</em></div>' for s, q in sorted(seman.items()))
pertos = "".join(f'<li><b>{e(x["mun"])}/{e(x["uf"])}</b><span>{x["km"]} km</span><em>{brl(x["v"], True)} · fecha {x["f"]:%d/%m}</em></li>' for x in perto)

CSS = """
@page { size: A4; margin: 0; }
* { box-sizing: border-box; }
body { margin: 0; font-family: 'Poppins', Arial, sans-serif; color: #26314F; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
.faixa { height: 7px; background: linear-gradient(90deg,#1BA4E0 0 10%,#26314F 10% 20%,#E91E78 20% 30%,#F7941D 30% 40%,#7CB342 40% 50%,#8E44AD 50% 60%,#E53935 60% 70%,#1BA4E0 70% 80%,#F7941D 80% 90%,#E91E78 90% 100%); }
.pag { width: 210mm; min-height: 297mm; padding: 0 16mm 14mm; position: relative; page-break-after: always; background: #F7F8FB;
  background-image: linear-gradient(#E6E9F2 1px, transparent 1px), linear-gradient(90deg, #E6E9F2 1px, transparent 1px); background-size: 9mm 9mm; }
.pag.capa { background: #fff; }
.topo { display: flex; justify-content: space-between; align-items: center; padding-top: 9mm; }
.topo img { height: 13mm; } .topo span { font: 500 10pt 'JetBrains Mono', monospace; letter-spacing: .12em; color: #5A6380; }
.mono { font-family: 'JetBrains Mono', monospace; letter-spacing: .14em; }
.capa .logo { height: 34mm; margin-top: 22mm; }
.capa .eyebrow { color: #E91E78; font: 600 11pt 'JetBrains Mono', monospace; letter-spacing: .14em; margin: 22mm 0 4mm; }
.capa h1 { font: 400 74pt/0.92 'Anton', Impact, sans-serif; margin: 0; text-transform: uppercase; }
.capa h1 span { color: #1BA4E0; display: block; }
.capa .sub { font-size: 14pt; line-height: 1.5; margin: 7mm 0 0; max-width: 165mm; }
.kpis { display: grid; grid-template-columns: repeat(4, 1fr); gap: 4mm; margin-top: 12mm; }
.kpi { background: #fff; border-radius: 4mm; padding: 4mm 5mm; box-shadow: 0 2mm 5mm rgba(38,49,79,.10); border-top: 1.6mm solid var(--c); }
.kpi b { display: block; font: 400 30pt/1 'Anton', Impact, sans-serif; color: var(--c); } .kpi span { font-size: 9.5pt; }
.caixa { background: #fff; border-radius: 4mm; padding: 6mm 7mm; box-shadow: 0 2mm 5mm rgba(38,49,79,.10); margin-top: 6mm; }
.caixa .rot { font: 500 8pt 'JetBrains Mono', monospace; letter-spacing: .14em; color: #5A6380; margin: 0 0 2mm; }
.grande { font: 400 46pt/1 'Anton', Impact, sans-serif; margin: 0; }
.rodape { position: absolute; left: 16mm; right: 16mm; bottom: 8mm; display: flex; justify-content: space-between; font-size: 8.5pt; color: #5A6380; }
h2 { font: 400 46pt/0.95 'Anton', Impact, sans-serif; text-transform: uppercase; margin: 8mm 0 6mm; } h2 span { color: #E91E78; display: block; }
.bar { display: grid; grid-template-columns: 34mm 1fr 10mm; gap: 3mm; align-items: center; font-size: 10pt; font-weight: 600; margin: 2.2mm 0; }
.bar i { height: 4mm; background: #E6E9F2; border-radius: 2mm; overflow: hidden; } .bar i b { display: block; height: 100%; background: #26314F; border-radius: 2mm; } .bar em { font-style: normal; text-align: right; }
.perto { list-style: none; padding: 0; margin: 0; } .perto li { display: grid; grid-template-columns: 1fr 22mm 58mm; gap: 3mm; padding: 2.2mm 0; border-top: 1px dashed #D5DAE6; font-size: 10pt; }
.perto li span { font: 400 14pt 'Anton', Impact, sans-serif; color: #1BA4E0; } .perto li em { font-style: normal; color: #5A6380; text-align: right; }
.sec { display: flex; justify-content: space-between; align-items: baseline; border-bottom: 1mm solid #1BA4E0; padding-bottom: 2mm; margin: 6mm 0 5mm; }
.sec h2 { margin: 0; font-size: 30pt; color: #1BA4E0; } .sec span { font-weight: 700; font-size: 11pt; }
.pag:not(.capa) .corpo { height: 252mm; overflow: hidden; }
#pool { width: 178mm; }
.card { display: grid; grid-template-columns: 25mm minmax(0,1fr) 40mm; gap: 3.5mm; background: #fff; border-radius: 4mm; padding: 4mm 4mm 4mm 3.5mm; margin-bottom: 4mm;
  border-left: 1.6mm solid #1BA4E0; box-shadow: 0 1.5mm 4mm rgba(38,49,79,.10); break-inside: avoid; page-break-inside: avoid; }
.c-esq { display: flex; flex-direction: column; align-items: center; gap: 2mm; }
.brasao { width: 16mm; height: 16mm; object-fit: contain; } .sem-brasao { width: 16mm; height: 16mm; border-radius: 3mm; background: #E9EDF6; display: grid; place-items: center; font: 400 18pt 'Anton', Impact, sans-serif; }
.uf { background: #E9EDF6; border-radius: 3mm; padding: 1.5mm 2.5mm; font-size: 8pt; font-weight: 700; }
.tags { display: flex; flex-wrap: wrap; gap: 1.5mm; } .tag { background: #E9EDF6; border-radius: 3mm; padding: .8mm 2.4mm; font-size: 7.5pt; font-weight: 700; } .t-doc { background: #DDF1FB; color: #1580B2; }
.c-meio h3 { margin: 1.5mm 0 0; font-size: 14pt; font-weight: 800; line-height: 1.15; } .c-meio h3 span { font-weight: 400; color: #5A6380; }
.org { margin: .3mm 0 0; font-size: 8pt; color: #5A6380; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.obj { margin: 1.5mm 0 0; font-size: 8.6pt; line-height: 1.35; display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }
.vol { margin: 1.5mm 0 0; font-size: 8.5pt; color: #1580B2; }
.itens { margin-top: 2mm; background: #F7F8FB; border-radius: 2.5mm; padding: 1.5mm 2.5mm; }
.rot { font: 500 7pt 'JetBrains Mono', monospace; letter-spacing: .14em; color: #5A6380; margin: 0 0 1mm; }
.itens ul { list-style: none; margin: 0; padding: 0; }
.itens li { display: grid; grid-template-columns: 5mm minmax(0,1fr) auto; column-gap: 2mm; align-items: baseline; font-size: 7.6pt; line-height: 1.3; padding: .8mm 0; border-top: 1px dashed #D5DAE6; }
.itens li:first-child { border-top: 0; } .itens li .d { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.itens li .q { font-weight: 700; white-space: nowrap; } .itens li .q i { font-style: normal; color: #1580B2; }
.itens li.mais { display: block; color: #5A6380; font-style: italic; }
.link { margin: 2.5mm 0 0; display: inline-block; background: #E9EDF6; border-radius: 2mm; padding: 1mm 2.5mm; font: 500 7.5pt 'JetBrains Mono', monospace; }
.c-dir { border-left: 1px dashed #D5DAE6; padding-left: 4mm; display: flex; flex-direction: column; }
.valor { font: 400 16pt/1.05 'Anton', Impact, sans-serif; margin: 0 0 2mm; } .valor.sig { font-size: 11pt; } .valor.longo { font-size: 13pt; white-space: nowrap; }
.datas { display: grid; gap: 1.2mm; margin-bottom: 2mm; }
.d-ab { display: flex; align-items: baseline; gap: 2mm; } .d-ab .rot { margin: 0; }
.abre { font: 400 13pt/1 'Anton', Impact, sans-serif; margin: 0; color: #1BA4E0; white-space: nowrap; } .abre small, .fecha small { font-size: 9pt; }
.fecha { font: 400 22pt/1 'Anton', Impact, sans-serif; margin: 0; } .fecha.urg { color: #E53935; } .ate { margin: .5mm 0 0; font-size: 7.5pt; color: #5A6380; }
.km { font: 400 14pt/1 'Anton', Impact, sans-serif; margin: 0 0 2mm; color: #7CB342; }
.qr { margin-top: auto; border: 1.2px solid #26314F; border-radius: 2.5mm; padding: 1mm; background: #fff; text-align: center; }
.qr-img img { width: 22mm; height: 22mm; display: block; image-rendering: pixelated; } .qr p { margin: 1mm 0 0; font-size: 5.6pt; line-height: 1.2; font-weight: 600; }
"""


PAGINA = f'''<section class="pag"><div class="faixa"></div><div class="topo"><img src="{LOGO}" alt="DigitalGov"><span class="secnum">DIGITALIZAÇÃO DE DOCUMENTOS</span></div><div class="corpo"></div>
<div class="rodape"><span>Fonte: PNCP · consulta em {agora:%d/%m/%Y %H:%M} · confira o edital antes de participar</span><span class="npag"></span></div></section>'''
CAB = f'<div class="sec"><h2>Digitalização de documentos</h2><span>{len(L)} licitações · {brl(tot, True)}</span></div>'
JS = """<script>
// distribui os cartões em páginas A4 medindo a altura real de cada um (nenhum cartão é cortado)
(async () => {
  await document.fonts.ready;
  const pool = document.getElementById('pool'), modelo = document.getElementById('modelo').innerHTML, cards = [...pool.children];
  let pag = null, corpo = null, n = 0;
  const nova = () => { const t = document.createElement('template'); t.innerHTML = modelo.trim(); pag = t.content.firstElementChild; document.body.insertBefore(pag, pool); corpo = pag.querySelector('.corpo'); n++;
    pag.querySelector('.secnum').textContent = 'DIGITALIZAÇÃO DE DOCUMENTOS · ' + n; if (n === 1) corpo.insertAdjacentHTML('beforeend', document.getElementById('cab').innerHTML); };
  nova();
  for (const c of cards) { corpo.appendChild(c); if (corpo.scrollHeight > corpo.clientHeight + 1 && corpo.children.length > 1) { nova(); corpo.appendChild(c); } }
  pool.remove();
  document.querySelectorAll('.pag').forEach((p, i) => { const e = p.querySelector('.npag, .rodape span:last-child'); if (e) e.textContent = String(i + 1).padStart(2, '0'); });
  document.body.dataset.pronto = '1';
})();
</script>"""


capa = f'''<section class="pag capa"><div class="faixa"></div><img class="logo" src="{LOGO}" alt="DigitalGov">
<p class="eyebrow">BRASIL · SÓ LICITAÇÕES QUE AINDA VÃO ACONTECER</p>
<h1>Digitalização<span>de documentos</span></h1>
<p class="sub">Licitações abertas de digitalização, gestão documental, GED e tratamento de acervo, com os itens de cada edital, QR code para abrir, dia que abre e fecha e a distância de {e(BASE_NOME)}/{e(BASE_UF)}.</p>
<div class="kpis"><div class="kpi" style="--c:#1BA4E0"><b>{len(L)}</b><span>licitações abertas</span></div><div class="kpi" style="--c:#F7941D"><b>{nit}</b><span>itens nos editais</span></div>
<div class="kpi" style="--c:#E53935"><b>{ate7}</b><span>fecham em até 7 dias</span></div><div class="kpi" style="--c:#7CB342"><b>{perto[0]["km"] if perto else "—"} km</b><span>a mais perto de {e(BASE_NOME)}</span></div></div>
<div class="caixa"><p class="rot">{len(L)} LICITAÇÕES · VALOR ESTIMADO SOMADO</p><p class="grande">{brl(tot, True)}</p>
<p style="margin:2mm 0 0;font-size:10pt;color:#5A6380">Estados com mais licitações: {", ".join(f"{u} ({q})" for u, q in ufs)}</p></div>
<div class="rodape"><span>Portal Nacional de Contratações Públicas · consulta em {agora:%d/%m/%Y %H:%M} · organizado por prazo</span><span>01</span></div></section>'''
resumo = f'''<section class="pag"><div class="faixa"></div><div class="topo"><img src="{LOGO}" alt="DigitalGov"><span>RESUMO</span></div>
<h2>Resumo da<span>digitalização</span></h2>
<div class="caixa"><p class="rot">MAIOR</p><p style="margin:0;font-size:12pt"><b>{e(maior["mun"]) if maior else ""}/{e(maior["uf"]) if maior else ""}</b> · {brl(maior["v"], True) if maior else ""} · fecha {maior["f"]:%d/%m} </p></div>
<div class="caixa"><p class="rot">QUANDO FECHAM AS PROPOSTAS</p>{barras}</div>
<div class="caixa"><p class="rot">MAIS PERTO DE {e(BASE_NOME.upper())}/{e(BASE_UF)} (LINHA RETA)</p><ul class="perto">{pertos}</ul></div>
<p style="font-size:8.5pt;color:#5A6380;margin-top:5mm">Editais do PNCP recebendo propostas com digitalização, gestão documental, GED, indexação, microfilmagem, guarda e tratamento de acervo. Fora: prazo vencido, suspensas, revogadas, impressão/reprografia e compra de equipamentos. Data em vermelho = fecha em até 7 dias. QR code leva ao edital no PNCP.</p>
<div class="rodape"><span>Fonte: PNCP · consulta em {agora:%d/%m/%Y %H:%M} · confira o edital antes de participar</span><span>02</span></div></section>'''
doc = f'''<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>Licitações Abertas · Digitalização</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Anton&family=JetBrains+Mono:wght@500;600&family=Poppins:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<style>{CSS}</style></head><body>{capa}{resumo}<div id="pool">{"".join(card(x, 0) for x in L)}</div>
<template id="modelo">{PAGINA}</template><template id="cab">{CAB}</template>{JS}</body></html>'''
open(saida, "w").write(doc)
print(f"{len(L)} licitações · {nit} itens · {sum(1 for x in L if BRASOES.get(slug(x['mun']) + '-' + x['uf'].lower()))} com brasão · html {len(doc)//1024} KB")
