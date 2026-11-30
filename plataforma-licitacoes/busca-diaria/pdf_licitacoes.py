"""PDF 'Licitações Abertas' (modelo DigitalGov) com TODAS as categorias: Digitalização e GED, UST e ponto de função,
Desenvolvimento (sprint e fábrica), Manutenção e sustentação de sistemas, Serviços de TIC.
Cada licitação: itens do edital, QR code (testável), dia que abre e fecha, distância até a cidade-base (padrão Alvorada de Minas/MG).
Fontes: lista geral do dia (todas.json) + busca profunda de digitalização (ultima.json) + detalhe e itens da API do PNCP.
Uso: python3 pdf_licitacoes.py todas.json doc_dir saida.html recursos_dir [cidade UF]   →   node html_para_pdf.js saida.html saida.pdf"""
import base64, csv, html, json, math, os, re, sys, urllib.request
import concurrent.futures as cf
from collections import Counter
from datetime import datetime, timedelta, timezone

import segno
from categorias_ti import CATS, RX_DOC_FORA_FORTE, candidata, categoria, metricas, nm

AQUI = os.path.dirname(os.path.abspath(__file__))
todas, doc_dir, saida, rec = sys.argv[1:5]
BASE_NOME, BASE_UF = (sys.argv[5], sys.argv[6]) if len(sys.argv) > 6 else ("Alvorada de Minas", "MG")
agora = (datetime.now(timezone.utc) - timedelta(hours=3)).replace(tzinfo=None); AG = agora.strftime("%Y-%m-%dT%H:%M")
NOME = {k: n for k, n, _, _ in CATS}; COR = {k: c for k, _, c, _ in CATS}; FUNDO = {k: f for k, _, _, f in CATS}

# ---------------- 1. candidatas
cands = {}
try:
    for t in json.load(open(f"{doc_dir}/ultima.json"))["licitacoes"]:
        cands[t["numero_controle_pncp"]] = {"tema": t, "cat": "doc"}
except (OSError, ValueError, KeyError):
    pass
for r in json.load(open(todas))["registros"]:
    if not r[7] or r[7] <= AG or r[7][:4] > str(agora.year + 2):
        continue
    if candidata(r[8]):
        cands.setdefault(r[0], {"cat": categoria(r[8]) or "?"})["lista"] = r
print(len(cands), "candidatas", Counter(x["cat"] for x in cands.values()), file=sys.stderr)


def get(url):
    for _ in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "licitacoes-relatorio"}), timeout=40) as f:
                return json.loads(f.read() or b"null")
        except Exception:  # noqa: BLE001
            continue
    return None


def partes(c):
    m = re.match(r"(\d{14})-\d-0*(\d+)/(\d{4})", c); return m.group(1), m.group(3), m.group(2)


def detalhar(c):
    cnpj, ano, seq = partes(c)
    d = get(f"https://pncp.gov.br/api/consulta/v1/orgaos/{cnpj}/compras/{ano}/{seq}") or {}
    it = []
    for p in range(1, 6):
        x = get(f"https://pncp.gov.br/api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{seq}/itens?pagina={p}&tamanhoPagina=500") or []
        it += x
        if len(x) < 500:
            break
    return c, d, it


CACHE = saida + ".cache.json"
det = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
for f_ in sys.argv[7:] if len(sys.argv) > 7 else []:  # caches extras de outras rodadas
    try:
        for k_, v_ in json.load(open(f_)).items():
            det.setdefault(k_, v_)
    except (OSError, ValueError):
        pass
falta = [c for c in cands if c not in det]
with cf.ThreadPoolExecutor(10) as ex:
    for n_, (c, d, it) in enumerate(ex.map(detalhar, falta), 1):
        det[c] = [d, it]
        if n_ % 100 == 0:
            json.dump(det, open(CACHE, "w"), ensure_ascii=False); print(n_, "detalhadas", file=sys.stderr)
json.dump(det, open(CACHE, "w"), ensure_ascii=False)

# ---------------- 2. linhas
UNID = {"pagina": "páginas", "caixa": "caixas", "metro_linear": "metros lineares", "registro": "registros", "hora": "horas", "ust": "UST", "pf": "PF"}
L = []
for c, x in cands.items():
    d, itens = det[c]
    t, r = x.get("tema") or {}, x.get("lista")
    sit = d.get("situacaoCompraNome") or t.get("situacao") or ""
    fim = (d.get("dataEncerramentoProposta") or t.get("encerramento") or (r[7] if r else "") or "")[:16]
    if not fim or fim <= AG or (sit and not sit.startswith("Divulgada")):
        continue
    obj = " ".join((d.get("objetoCompra") or t.get("objeto") or (r[8] if r else "")).split())
    txt_it = " ".join(f"{i.get('descricao') or ''} {i.get('unidadeMedida') or ''}" for i in itens)
    cat = "doc" if t and not RX_DOC_FORA_FORTE.search(nm(obj)) else categoria(obj, txt_it)
    if not cat:
        continue
    uo = d.get("unidadeOrgao") or {}
    v = d.get("valorTotalEstimado")
    v = v if v is not None else (t.get("valor") if t else (r[5] if r else None))
    vol = " · ".join(f"{q:,.0f}".replace(",", ".") + " " + UNID.get(k, k) for k, q in (t.get("vol") or {}).items() if q and q >= 10 and k in UNID)
    cnpj, ano, seq = partes(c)
    L.append({"c": c, "cat": cat, "org": (d.get("orgaoEntidade") or {}).get("razaoSocial") or t.get("orgao_nome") or (r[1] if r else ""),
              "mun": uo.get("municipioNome") or t.get("municipio_nome") or (r[2] if r else ""), "uf": uo.get("ufSigla") or t.get("uf") or (r[3] if r else ""),
              "mod": d.get("modalidadeNome") or t.get("modalidade") or (r[4] if r else ""), "srp": bool(d.get("srp")),
              "ini": (d.get("dataAberturaProposta") or t.get("abertura") or (r[12] if r else "") or "")[:16], "fim": fim, "obj": obj,
              "met": metricas(obj, txt_it), "v": v if v and v < 2e9 else 0, "lp": f"https://pncp.gov.br/app/editais/{cnpj}/{ano}/{seq}", "vol": vol, "itens": itens,
              "esf": {"M": "Municipal", "E": "Estadual", "F": "Federal", "D": "Distrital"}.get((d.get("orgaoEntidade") or {}).get("esferaId") or "", "")})
vistos, U = set(), []
for x in sorted(L, key=lambda x: x["fim"]):
    k = (x["org"], round(x["v"] or 0), nm(x["obj"])[:50])
    if k not in vistos:
        vistos.add(k); U.append(x)
L = U

# ---------------- 3. distância, datas
slug = lambda s: re.sub(r"[^a-z0-9]+", "-", nm(s)).strip("-")  # noqa: E731
UFC = {"11": "RO", "12": "AC", "13": "AM", "14": "RR", "15": "PA", "16": "AP", "17": "TO", "21": "MA", "22": "PI", "23": "CE", "24": "RN", "25": "PB", "26": "PE", "27": "AL", "28": "SE",
       "29": "BA", "31": "MG", "32": "ES", "33": "RJ", "35": "SP", "41": "PR", "42": "SC", "43": "RS", "50": "MS", "51": "MT", "52": "GO", "53": "DF"}
GEO = {(slug(r["nome"]), UFC.get(r["codigo_uf"])): (float(r["latitude"]), float(r["longitude"])) for r in csv.DictReader(open(os.path.join(AQUI, "..", "painel-estatico", "geo", "municipios.csv"), encoding="utf-8"))}
BASE = GEO[(slug(BASE_NOME), BASE_UF)]


def km(a, b):
    p = math.pi / 180
    d = 0.5 - math.cos((b[0] - a[0]) * p) / 2 + math.cos(a[0] * p) * math.cos(b[0] * p) * (1 - math.cos((b[1] - a[1]) * p)) / 2
    return 12742 * math.asin(math.sqrt(d))


for x in L:
    g = GEO.get((slug(x["mun"]), x["uf"])); x["km"] = round(km(BASE, g)) if g else None
    x["f"] = datetime.fromisoformat(x["fim"]); x["i"] = datetime.fromisoformat(x["ini"]) if x["ini"] else None
    x["dias"] = (x["f"].date() - agora.date()).days
ORD = [k for k, _, _, _ in CATS]
L.sort(key=lambda x: (ORD.index(x["cat"]), x["f"], -(x["v"] or 0)))
print(len(L), "abertas", Counter(x["cat"] for x in L), file=sys.stderr)
if os.environ.get("SO_CAT"):  # um PDF só de algumas categorias (ex.: SO_CAT=doc ou SO_CAT=ust,dev)
    L = [x for x in L if x["cat"] in os.environ["SO_CAT"].split(",")]

# ---------------- 4. HTML
def data_uri(path, mime="image/png"):
    return f"data:{mime};base64," + base64.b64encode(open(path, "rb").read()).decode()


LOGO = data_uri(os.path.join(rec, "logo.png"))
BR_DIR = os.path.join(rec, "brasoes")
BRASOES = {f[:-4]: os.path.join(BR_DIR, f) for f in os.listdir(BR_DIR)} if os.path.isdir(BR_DIR) else {}
_cache_br = {}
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


UN = [(r"ponto de fun|^pf\b", "PF"), (r"\bust\b|servico tecnico", "UST"), (r"^unidade|^und?\b|^un\b", "un"), (r"^milheiro|^mil\b", "milheiro"), (r"^pagina|^pag", "pág"), (r"^caixa|^cx", "cx"),
      (r"metro linear|^ml\b", "m linear"), (r"^hora|^h\b", "h"), (r"^mes|^meses", "mês"), (r"^servico|^serv", "serv"), (r"^lote", "lote"), (r"^ano", "ano"), (r"^licen", "licença")]


def un(u):
    s_ = nm(u)
    for rx, c in UN:
        if re.search(rx, s_):
            return c
    return (u or "").strip()[:10].lower()


def qr(url):  # PNG preto no branco com a margem branca obrigatória (4 módulos)
    return f'<img src="{segno.make(url, error="q").png_data_uri(scale=5, border=4, dark="#000000", light="#FFFFFF")}" alt="QR code do edital">'


def brasao(x):
    b = BRASOES.get(f"{slug(x['mun'])}-{x['uf'].lower()}")
    if not b:
        return f'<div class="sem-brasao">{e(x["uf"])}</div>'
    if b not in _cache_br:
        from io import BytesIO
        from PIL import Image
        im = Image.open(b).convert("RGBA"); im.thumbnail((110, 110)); fundo = Image.new("RGB", im.size, "white"); fundo.paste(im, mask=im.split()[3])
        buf = BytesIO(); fundo.quantize(64).save(buf, "PNG", optimize=True)
        _cache_br[b] = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    return f'<img class="brasao" src="{_cache_br[b]}" alt="">'


def card(x):
    its = x["itens"] or []; linhas = []
    for i in its[:5]:
        d = " ".join((i.get("descricao") or "").split()); q = i.get("quantidade") or 0; u = i.get("unidadeMedida") or ""
        vu = i.get("valorUnitarioEstimado"); preco = " · sigiloso" if i.get("orcamentoSigiloso") else (f" × {brl(vu)}" if vu else "")
        linhas.append(f'<li><b>{e(i.get("numeroItem"))}</b><span class="d">{e(d[:140])}</span><span class="q">{num(q)} {e(un(u))}<i>{preco}</i></span></li>')
    resto = f'<li class="mais">+ {len(its) - 5} itens no edital (abra pelo QR code)</li>' if len(its) > 5 else ""
    falta = "hoje" if x["dias"] <= 0 else "amanhã" if x["dias"] == 1 else f"faltam {x['dias']} dias"
    abre = f'{x["i"]:%d/%m} <small>{SEM[x["i"].weekday()]} · {x["i"]:%H:%M}</small>' if x["i"] else "não informado"
    dist = f'{x["km"]:,} km'.replace(",", ".") if x["km"] is not None else "—"
    k = x["cat"]
    return f'''<article class="card" style="--c:{COR[k]};--cf:{FUNDO[k]}">
  <div class="c-esq">{brasao(x)}<span class="uf">{e(x["uf"])}</span><div class="qr"><div class="qr-img">{qr(x["lp"])}</div><p>aponte a câmera<br>e abra o edital</p></div></div>
  <div class="c-meio">
    <div class="tags"><span class="tag t-cat">{e(NOME[k])}</span>{"".join(f'<span class="tag t-met">{"🏃 " if m == "Sprint" else ""}{m}</span>' for m in x["met"])}<span class="tag">{e(x["mod"])}{" · registro de preço" if x["srp"] else ""}</span></div>
    <h3>{e(x["mun"])} <span>· {e(x["uf"])}</span></h3>
    <p class="org">{e(x["org"].title())}{(" · " + e(x["esf"])) if x["esf"] else ""}</p>
    <p class="obj">{e(x["obj"][:300])}</p>
    {f'<p class="vol">📦 Volume lido no edital: <b>{e(x["vol"])}</b></p>' if x["vol"] else ""}
    <div class="itens"><p class="rot">ITENS DO EDITAL ({len(its)})</p><ul>{"".join(linhas) or '<li class="mais">Itens não publicados no PNCP — ver edital</li>'}{resto}</ul></div>
    <p class="link">{e(x["lp"].replace("https://", ""))}</p>
  </div>
  <div class="c-dir">
    <p class="rot">VALOR ESTIMADO</p><p class="valor {"sig" if not x["v"] else "longo" if len(brl(x["v"])) > 13 else ""}">{brl(x["v"])}</p>
    <div class="datas"><div class="d-ab"><p class="rot">ABRE</p><p class="abre">{abre}</p></div>
      <div class="d-fe"><p class="rot">FECHA (PROPOSTA)</p><p class="fecha {"urg" if x["dias"] <= 7 else ""}">{x["f"]:%d/%m} <small>{SEM[x["f"].weekday()]}</small></p><p class="ate">até {x["f"]:%H:%M} · {falta}</p></div></div>
    <p class="rot">DISTÂNCIA</p><p class="km">📍 {dist}</p><p class="ate">de {e(BASE_NOME)}/{e(BASE_UF)} (linha reta)</p>
  </div>
</article>'''


src = open(os.path.join(AQUI, "pdf_digitalizacao.py")).read()
CSS = re.search(r'CSS = """(.*?)"""', src, re.S).group(1)
CSS += """
.card { border-left-color: var(--c); } .t-cat { background: var(--cf); color: var(--c); } .itens li .q i { color: var(--c); } .sec { border-bottom-color: var(--c); } .sec h2 { color: var(--c); }
.capa h1 span { color: #1BA4E0; } .kpis.cinco { grid-template-columns: repeat(5, 1fr); gap: 3mm; margin-top: 9mm; } .kpis.cinco .kpi { padding: 3mm 3.5mm; } .kpis.cinco b { font-size: 24pt; } .kpis.cinco span { font-size: 8pt; line-height: 1.25; display: block; }
.pag.capa { height: 297mm; overflow: hidden; } .capa .logo { margin-top: 16mm; height: 30mm; } .capa .eyebrow { margin: 14mm 0 3mm; } .capa h1 { font-size: 66pt; } .capa .sub { font-size: 12.5pt; margin-top: 5mm; }
.tipo { display: grid; grid-template-columns: 1fr 26mm 42mm; gap: 3mm; align-items: center; background: #fff; border-radius: 4mm; padding: 4mm 5mm; margin-bottom: 3mm; border-left: 1.6mm solid var(--c); box-shadow: 0 1.5mm 4mm rgba(38,49,79,.10); }
.tipo h4 { margin: 0; color: var(--c); font-size: 13pt; font-weight: 800; } .tipo p { margin: .5mm 0 0; font-size: 8.5pt; color: #5A6380; }
.tipo b.n { font: 400 26pt/1 'Anton', Impact, sans-serif; } .tipo b.v { font: 400 18pt/1 'Anton', Impact, sans-serif; }
/* ---- versão leve para impressão: fundo branco, sem quadriculado, sem sombras, bordas finas ---- */
.pag, .pag.capa { background: #fff !important; background-image: none !important; }
.faixa { height: 2.2mm; background: #26314F; }
.card, .kpi, .caixa, .tipo { box-shadow: none !important; border: 0.3mm solid #C9CFDC; }
.card { border-left: 1.4mm solid var(--c); border-radius: 2.5mm; padding: 3mm 3.5mm 3mm 3mm; margin-bottom: 3mm; grid-template-columns: 24mm minmax(0,1fr) 38mm; }
.kpi { border-top: 1.2mm solid var(--c); } .tipo { border-left: 1.4mm solid var(--c); }
.itens { background: #fff; border: 0.25mm solid #E1E5EE; padding: 1mm 2mm; } .itens li { font-size: 7.3pt; padding: .5mm 0; }
.tag, .uf, .link, .sem-brasao { background: #fff; border: 0.25mm solid #C9CFDC; } .t-met { border-color: #26314F; font-weight: 800; } .t-cat { background: #fff; border-color: var(--c); }
.obj { -webkit-line-clamp: 2; font-size: 8.3pt; } .c-meio h3 { font-size: 13pt; margin-top: 1mm; } .org { font-size: 7.6pt; }
.valor { font-size: 14pt; } .valor.longo { font-size: 12pt; } .fecha { font-size: 18pt; } .abre { font-size: 12pt; } .km { font-size: 12pt; margin-bottom: 1mm; }
.qr { border-width: 0.3mm; } .qr-img img { width: 20mm; height: 20mm; } .brasao { width: 13mm; height: 13mm; } .sem-brasao { width: 13mm; height: 13mm; font-size: 13pt; }
.capa .logo { height: 24mm; } .capa h1 { font-size: 60pt; } .grande { font-size: 38pt; }
.pag:not(.capa) .corpo { height: 256mm; }
"""
tot = sum(x["v"] for x in L); nit = sum(len(x["itens"] or []) for x in L)
seman = Counter(x["f"].date() - timedelta(days=x["f"].weekday()) for x in L); mx = max(seman.values()) if seman else 1
perto = sorted([x for x in L if x["km"] is not None], key=lambda x: x["km"])[:7]
ufs = Counter(x["uf"] for x in L).most_common(10)
rod = lambda: f'<div class="rodape"><span>Fonte: PNCP · consulta em {agora:%d/%m/%Y %H:%M} · confira o edital antes de participar</span><span class="npag"></span></div>'  # noqa: E731
kp = "".join(f'<div class="kpi" style="--c:{COR[k]}"><b>{sum(1 for x in L if x["cat"] == k)}</b><span>{e(NOME[k])}</span></div>' for k in ORD)
capa = f'''<section class="pag capa"><div class="faixa"></div><img class="logo" src="{LOGO}" alt="DigitalGov">
<p class="eyebrow">BRASIL · SÓ LICITAÇÕES QUE AINDA VÃO ACONTECER</p><h1>Licitações<span>abertas</span></h1>
<p class="sub">Digitalização e GED, UST e ponto de função, desenvolvimento (sprint e fábrica), manutenção e sustentação de sistemas e serviços técnicos de TI — com os itens de cada edital, QR code para abrir, dia que abre e fecha e a distância de {e(BASE_NOME)}/{e(BASE_UF)}.</p>
<div class="kpis cinco">{kp}</div>
<div class="caixa"><p class="rot">{len(L)} LICITAÇÕES · {nit} ITENS · VALOR ESTIMADO SOMADO</p><p class="grande">{brl(tot, True)}</p>
<p style="margin:2mm 0 0;font-size:10pt;color:#5A6380">Estados com mais licitações: {", ".join(f"{u} ({q})" for u, q in ufs)}</p></div>{rod()}</section>'''
tipos = ""
for k in ORD:
    xs = [x for x in L if x["cat"] == k]
    if not xs:
        continue
    mai = max(xs, key=lambda x: x["v"]); prox = min([x for x in xs if x["km"] is not None] or xs, key=lambda x: x["km"] or 0)
    tipos += f'''<div class="tipo" style="--c:{COR[k]}"><div><h4>{e(NOME[k])}</h4><p>Maior: {e(mai["mun"])}/{e(mai["uf"])} · {brl(mai["v"], True)}</p><p>Mais perto de {e(BASE_NOME)}: {e(prox["mun"])}/{e(prox["uf"])} · {prox["km"]} km</p></div>
<div><p class="rot">LICITAÇÕES</p><b class="n">{len(xs)}</b></div><div><p class="rot">VALOR SOMADO</p><b class="v">{brl(sum(x["v"] for x in xs), True)}</b></div></div>'''
sem_ord = sorted(seman.items()); prim, depois = sem_ord[:5], sum(q for _, q in sem_ord[5:])
barras = "".join(f'<div class="bar"><span>Semana de {s:%d/%m}</span><i><b style="width:{100*q/mx:.0f}%"></b></i><em>{q}</em></div>' for s, q in prim)
if depois:
    barras += f'<div class="bar"><span>Depois de {sem_ord[5][0]:%d/%m}</span><i><b style="width:{100*depois/mx:.0f}%"></b></i><em>{depois}</em></div>'
pertos = "".join(f'<li><b>{e(x["mun"])}/{e(x["uf"])} · <span style="font:600 8pt Poppins;color:{COR[x["cat"]]}">{e(NOME[x["cat"]])}</span></b><span>{x["km"]} km</span><em>{brl(x["v"], True)} · fecha {x["f"]:%d/%m}</em></li>' for x in perto)
resumo = f'''<section class="pag"><div class="faixa"></div><div class="topo"><img src="{LOGO}" alt="DigitalGov"><span>RESUMO</span></div>
<h2>Resumo por<span>tipo de serviço</span></h2>{tipos}{rod()}</section>
<section class="pag"><div class="faixa"></div><div class="topo"><img src="{LOGO}" alt="DigitalGov"><span>RESUMO</span></div>
<div class="caixa"><p class="rot">QUANDO FECHAM AS PROPOSTAS</p>{barras}</div>
<div class="caixa"><p class="rot">MAIS PERTO DE {e(BASE_NOME.upper())}/{e(BASE_UF)} (LINHA RETA)</p><ul class="perto">{pertos}</ul></div>
<p style="font-size:8.5pt;color:#5A6380;margin-top:5mm">Editais do PNCP recebendo propostas. Fora: prazo vencido, suspensas, revogadas, compra de equipamentos, revenda de licenças (Microsoft, antivírus etc.), impressão. Data em vermelho = fecha em até 7 dias. O QR code de cada cartão abre o edital no PNCP.</p>{rod()}</section>'''
PAGINA = f'<section class="pag"><div class="faixa"></div><div class="topo"><img src="{LOGO}" alt="DigitalGov"><span class="secnum"></span></div><div class="corpo"></div>{rod()}</section>'
pools = "".join(f'<div class="pool" data-nome="{e(NOME[k].upper())}" data-cab="{e(f"""<div class="sec" style="--c:{COR[k]}"><h2>{NOME[k]}</h2><span>{sum(1 for x in L if x["cat"] == k)} licitações · {brl(sum(x["v"] for x in L if x["cat"] == k), True)}</span></div>""")}">'
                + "".join(card(x) for x in L if x["cat"] == k) + "</div>" for k in ORD if any(x["cat"] == k for x in L))
JS = """<script>
// distribui os cartões em páginas A4 medindo a altura real (nenhum cartão cortado); cada categoria começa em página nova
(async () => {
  await document.fonts.ready;
  const modelo = document.getElementById('modelo').innerHTML;
  for (const pool of [...document.querySelectorAll('.pool')]) {
    let pag = null, corpo = null, n = 0; const nome = pool.dataset.nome;
    const nova = () => { const t = document.createElement('template'); t.innerHTML = modelo.trim(); pag = t.content.firstElementChild; document.body.insertBefore(pag, pool);
      corpo = pag.querySelector('.corpo'); n++; pag.querySelector('.secnum').textContent = nome + ' · ' + n; if (n === 1) corpo.insertAdjacentHTML('beforeend', pool.dataset.cab); };
    nova();
    for (const c of [...pool.children]) { corpo.appendChild(c); if (corpo.scrollHeight > corpo.clientHeight + 1 && corpo.children.length > 1) { nova(); corpo.appendChild(c); } }
    pool.remove();
  }
  document.querySelectorAll('.pag').forEach((p, i) => { const s = p.querySelector('.npag'); if (s) s.textContent = String(i + 1).padStart(2, '0'); });
  document.body.dataset.pronto = '1';
})();
</script>"""
doc = f'''<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>Licitações Abertas</title>
<link href="https://fonts.googleapis.com/css2?family=Anton&family=JetBrains+Mono:wght@500;600&family=Poppins:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<style>{CSS}</style></head><body>{capa}{resumo}{pools}<template id="modelo">{PAGINA}</template>{JS}</body></html>'''
doc = doc.replace("#pool {", ".pool {")
open(saida, "w").write(doc)
print(f"{len(L)} licitações · {nit} itens · " + " · ".join(f"{NOME[k]}: {sum(1 for x in L if x['cat'] == k)}" for k in ORD))
