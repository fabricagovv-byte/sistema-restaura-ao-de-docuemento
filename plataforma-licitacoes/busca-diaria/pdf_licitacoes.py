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
from categorias_ti import CATS, RX_DOC_FORA_FORTE, candidata, categoria, fixo_mensal, metricas, nm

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
    if candidata(r[8]) or r[0] in os.environ.get("SO_CTL", "").split(","):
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
    fm = fixo_mensal(obj, itens) if os.environ.get("MENSAL") else None  # MENSAL=1: só contratos de TI cobrados por mês
    if os.environ.get("MENSAL"):
        cat = "mensal" if fm else None
    if not cat and c in os.environ.get("SO_CTL", "").split(","):  # licitação pedida pelo número de controle: entra mesmo fora das categorias
        cat = "tic"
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
              "met": metricas(obj, txt_it), "mensal": fm[0] if fm else 0, "meses": fm[1] if fm else 0, "v": v if v and v < 2e9 else 0, "lp": f"https://pncp.gov.br/app/editais/{cnpj}/{ano}/{seq}", "vol": vol, "itens": itens,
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
if os.environ.get("NOVAS"):  # NOVAS=7: só as publicadas no PNCP nos últimos N dias
    _desde = (agora - timedelta(days=int(os.environ["NOVAS"]))).strftime("%Y-%m-%dT%H:%M")
    L = [x for x in L if ((det.get(x["c"]) or [{}])[0] or {}).get("dataPublicacaoPncp", "")[:16] >= _desde]
if os.environ.get("SO_CTL"):  # só as licitações pedidas (número de controle PNCP, separados por vírgula)
    L = [x for x in L if x["c"] in os.environ["SO_CTL"].split(",")]
NUVEM = re.compile(r"nuvem|cloud|\bsaas\b|software como servico|hospedagem|data ?center|datacenter|\biaas\b|\bpaas\b|colocation|computacao em nuvem|multinuvem|hiperconverg")
def _e_nuvem(x):  # nuvem no objeto, ou itens de nuvem com mais da metade do valor dos itens
    if NUVEM.search(nm(x["obj"])):
        return True
    tot = sum((i.get("valorTotal") or 0) for i in (x["itens"] or [])); nuv = sum((i.get("valorTotal") or 0) for i in (x["itens"] or []) if NUVEM.search(nm(i.get("descricao"))))
    if tot > 0:
        return nuv / tot > 0.5
    its = x["itens"] or []  # valor sigiloso: decide pela quantidade de itens de nuvem/SaaS
    return bool(its) and sum(1 for i in its if NUVEM.search(nm(i.get("descricao")))) / len(its) > 0.5


if os.environ.get("SEM_NUVEM"):  # tira serviço em nuvem
    L = [x for x in L if not _e_nuvem(x)]
QRX = re.compile(r"\bust\b|unidades? de servicos? tecnicos?|pontos? de funcao|\bpf\b|\bhoras?\b|\bhst\b")
for x in L:  # quantidade de esforço (UST, PF, horas) somada dos itens
    x["qtd"] = sum((i.get("quantidade") or 0) for i in (x["itens"] or []) if QRX.search(nm(f"{i.get('unidadeMedida') or ''} {i.get('descricao') or ''}")))
    mx = max(x["itens"] or [{}], key=lambda i: i.get("quantidade") or 0)
    x["qmax"] = [mx.get("quantidade") or 0, mx.get("unidadeMedida") or "", " ".join((mx.get("descricao") or "").split())[:90], mx.get("valorUnitarioEstimado")]
if os.environ.get("RESUMO_JSON"):
    json.dump([{k: (v if k not in ("f", "i") else str(v)) for k, v in x.items() if k not in ("itens",)} | {"nit": len(x["itens"] or [])} for x in L], open(os.environ["RESUMO_JSON"], "w"), ensure_ascii=False, default=str)
TOP = int(os.environ.get("TOP") or 0)  # TOP=20: só as N de maior valor (ORDEM=qtd: maior quantidade; ORDEM=mensal: maior valor por mês)
if TOP:
    chave = {"qtd": lambda x: -x["qmax"][0], "mensal": lambda x: -(x.get("mensal") or 0)}.get(os.environ.get("ORDEM"), lambda x: -(x["v"] or 0))
    L = sorted(L, key=chave)[:TOP]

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


def linha_item(i):
    d = " ".join((i.get("descricao") or "").split()); q = i.get("quantidade") or 0; u = i.get("unidadeMedida") or ""
    sig = i.get("orcamentoSigiloso"); vu = i.get("valorUnitarioEstimado"); vt = i.get("valorTotal")
    pu = "sigiloso" if sig else (brl(vu) if vu else "—"); pt = "sigiloso" if sig else (brl(vt) if vt else "—")
    return f'<tr><td class="n">{e(i.get("numeroItem"))}</td><td class="d"><span>{e(d[:240])}</span></td><td class="q">{num(q)}</td><td class="u">{e(un(u))}</td><td class="r">{pu}</td><td class="r t">{pt}</td></tr>'


CAB_TAB = '<thead><tr><th>Nº</th><th>Descrição do item</th><th>Qtd</th><th>Un.</th><th>Preço unit.</th><th>Total</th></tr></thead>'
PRIMEIROS, POR_CONT = 12, 26


def card(x):
    """Ficha completa: cabeçalho + TODOS os itens. Itens que não cabem continuam em blocos 'continuação' (o paginador mede cada bloco)."""
    its = x["itens"] or []
    falta = "hoje" if x["dias"] <= 0 else "amanhã" if x["dias"] == 1 else f"faltam {x['dias']} dias"
    abre = f'{x["i"]:%d/%m} <small>{SEM[x["i"].weekday()]} · {x["i"]:%H:%M}</small>' if x["i"] else "não informado"
    dist = f'{x["km"]:,} km'.replace(",", ".") if x["km"] is not None else "—"
    k = x["cat"]; estilo = f'style="--c:{COR[k]};--cf:{FUNDO[k]}"'
    mets = "".join(f'<span class="tag t-met">{"🏃 " if m == "Sprint" else ""}{m}</span>' for m in x["met"])
    ouro = '<span class="tag t-ouro">★ Dourado</span>' if x.get("ouro") else ""
    soma_it = sum((i.get("valorTotal") or 0) for i in its if not i.get("orcamentoSigiloso"))
    tab = f'<table class="tab-itens">{CAB_TAB}<tbody>{"".join(linha_item(i) for i in its[:PRIMEIROS])}</tbody></table>' if its else '<p class="sem-itens">Itens não publicados no PNCP — ver edital pelo QR code.</p>'
    segue = f'<p class="segue">continua: itens {PRIMEIROS + 1} a {len(its)} na sequência ↓</p>' if len(its) > PRIMEIROS else ""
    blocos = [f'''<article class="card ficha" {estilo}>
  <div class="f-topo">
    <div class="c-esq">{brasao(x)}<span class="uf">{e(x["uf"])}</span><div class="qr"><div class="qr-img">{qr(x["lp"])}</div><p>aponte a câmera<br>e abra o edital</p></div></div>
    <div class="c-meio">
      <div class="tags"><span class="tag t-cat">{e(NOME[k])}</span>{mets}{ouro}<span class="tag">{e(x["mod"])}{" · registro de preço" if x["srp"] else ""}</span></div>
      <h3>{e(x["mun"])} <span>· {e(x["uf"])}</span></h3>
      <p class="org">{e(x["org"].title())}{(" · " + e(x["esf"])) if x["esf"] else ""}</p>
      <p class="obj">{e(x["obj"][:520])}</p>
      {f'<p class="vol">📦 Volume lido no edital: <b>{e(x["vol"])}</b></p>' if x["vol"] else ""}
      <p class="link">{e(x["lp"].replace("https://", ""))}</p>
    </div>
    <div class="c-dir">
      <p class="rot">VALOR ESTIMADO</p><p class="valor {"sig" if not x["v"] else "longo" if len(brl(x["v"])) > 13 else ""}">{brl(x["v"])}</p>{f'<p class="rot">FIXO MENSAL</p><p class="mensal">{brl(x["mensal"])}<small>/mês{f" × {num(x['meses'])} meses" if x["meses"] else ""}</small></p>' if x.get("mensal") else ""}
      <div class="datas"><div class="d-ab"><p class="rot">ABRE</p><p class="abre">{abre}</p></div>
        <div class="d-fe"><p class="rot">FECHA (PROPOSTA)</p><p class="fecha {"urg" if x["dias"] <= 7 else ""}">{x["f"]:%d/%m} <small>{SEM[x["f"].weekday()]}</small></p><p class="ate">até {x["f"]:%H:%M} · {falta}</p></div></div>
      <p class="rot">DISTÂNCIA</p><p class="km">📍 {dist}</p><p class="ate">de {e(BASE_NOME)}/{e(BASE_UF)} (linha reta)</p>
      <p class="rot" style="margin-top:2mm">ITENS</p><p class="nits"><b>{len(its)}</b>{f" · soma {brl(soma_it, True)}" if soma_it else ""}</p>
    </div>
  </div>
  <p class="rot tit-itens">TODOS OS ITENS DO EDITAL ({len(its)})</p>{tab}{segue}
</article>''']
    for a in range(PRIMEIROS, len(its), POR_CONT):
        b = its[a:a + POR_CONT]
        blocos.append(f'''<article class="card cont" {estilo}><p class="cont-tit"><b>{e(x["mun"])}/{e(x["uf"])}</b> · {e(x["org"].title()[:70])} · itens {a + 1} a {a + len(b)} de {len(its)} (continuação)</p>
<table class="tab-itens">{CAB_TAB}<tbody>{"".join(linha_item(i) for i in b)}</tbody></table></article>''')
    return "".join(blocos)


def pontos(x):
    """Nota 'Dourado' (0–100): valor, tempo para preparar, distância de Alvorada, métrica UST/PF/Sprint, foco DigitalGov."""
    v = x["v"] or 0; n = 0
    n += min(35, max(0, 9 * math.log10(v / 1e4))) if v > 1e4 else 0
    n += 15 if x["dias"] >= 7 else 9 if x["dias"] >= 4 else 3 if x["dias"] >= 2 else -30
    km_ = x["km"] if x["km"] is not None else 9999
    n += 20 if km_ <= 150 else 13 if km_ <= 400 else 7 if km_ <= 900 else 2
    n += 12 if set(x["met"]) & {"UST", "PF", "Sprint"} else 0
    n += 10 if x["cat"] == "doc" else 6 if x["cat"] in ("ust", "dev") else 0
    n += 5 if x["vol"] else 0
    return round(min(100, n))


for x in L:
    x["nota"] = pontos(x)
OURO = sorted([x for x in L if x["dias"] >= 2], key=lambda x: -x["nota"])[:10]
for x in OURO:
    x["ouro"] = True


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
.mensal { margin: 0 0 2mm; font: 400 13pt/1.1 'Anton', Impact, sans-serif; color: #0E9F6E; } .mensal small { font: 600 7.5pt Poppins, sans-serif; color: #5A6380; margin-left: 1mm; }
.ficha { display: block; padding: 3.5mm; } .f-topo { display: grid; grid-template-columns: 24mm minmax(0,1fr) 40mm; gap: 3.5mm; }
.ficha .obj { -webkit-line-clamp: 4; } .nits { margin: 0; font-size: 8pt; } .nits b { font: 400 13pt 'Anton', Impact, sans-serif; }
.tit-itens { margin: 3mm 0 1mm; }
.tab-itens { width: 100%; border-collapse: collapse; font-size: 7.2pt; line-height: 1.25; table-layout: fixed; }
.tab-itens th { text-align: left; font: 600 6.5pt 'JetBrains Mono', monospace; letter-spacing: .06em; color: #5A6380; border-bottom: 0.35mm solid var(--c); padding: .8mm 1mm; }
.tab-itens td { border-bottom: 0.2mm solid #E1E5EE; padding: .8mm 1mm; vertical-align: top; }
.tab-itens th:nth-child(1), .tab-itens td.n { width: 7mm; } .tab-itens th:nth-child(3), .tab-itens td.q { width: 17mm; text-align: right; } .tab-itens th:nth-child(4), .tab-itens td.u { width: 13mm; }
.tab-itens th:nth-child(5), .tab-itens th:nth-child(6), .tab-itens td.r { width: 24mm; text-align: right; white-space: nowrap; } .tab-itens td.t { font-weight: 700; }
.tab-itens td.d span { display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.tab-itens tr:nth-child(even) td { background: #FAFBFD; }
.segue { margin: 1mm 0 0; font-size: 7pt; color: #5A6380; font-style: italic; text-align: right; }
.card.cont { display: block; padding: 2.5mm 3.5mm; } .cont-tit { margin: 0 0 1.5mm; font-size: 8pt; color: #26314F; }
.sem-itens { font-size: 8pt; color: #5A6380; font-style: italic; margin: 1mm 0 0; }
.t-ouro { background: #FFF7DB !important; border-color: #C9A227 !important; color: #8A6A00; font-weight: 800; }
.h-ouro { color: #C9A227; } .h-ouro span { color: #26314F; } .ouro-sub { font-size: 9.5pt; color: #5A6380; margin: -2mm 0 4mm; }
.ouro-l { display: grid; grid-template-columns: 10mm minmax(0,1fr) 18mm 16mm; gap: 3mm; align-items: center; border: 0.3mm solid #E3D08A; border-left: 1.4mm solid #C9A227; border-radius: 2.5mm; padding: 1.2mm 3mm; margin-bottom: 1.6mm; }
.pag.ouro h2 { margin: 4mm 0 3mm; font-size: 30pt; } .pag.ouro h2 span { display: inline; margin-left: 3mm; } .ouro-sub { margin: 0 0 3mm !important; font-size: 8.8pt !important; }
.ouro-l .pos { font: 400 20pt/1 'Anton', Impact, sans-serif; color: #C9A227; text-align: center; }
.o-cid { margin: 0; font-weight: 800; font-size: 10.5pt; } .o-cid span { font-weight: 600; font-size: 8pt; color: var(--c); }
.o-org { margin: .5mm 0 0; font-size: 7.5pt; color: #5A6380; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; } .o-mot { margin: .8mm 0 0; font-size: 7.8pt; font-weight: 600; }
.ouro-d .rot { margin: 0; } .o-fe { margin: 0 0 1mm; font: 400 14pt/1 'Anton', Impact, sans-serif; } .o-nota { margin: 0; font: 400 14pt/1 'Anton', Impact, sans-serif; color: #C9A227; }
.ouro-q img { width: 14mm; height: 14mm; display: block; }
"""
tot = sum(x["v"] for x in L); nit = sum(len(x["itens"] or []) for x in L)
seman = Counter(x["f"].date() - timedelta(days=x["f"].weekday()) for x in L); mx = max(seman.values()) if seman else 1
perto = sorted([x for x in L if x["km"] is not None], key=lambda x: x["km"])[:7]
ufs = Counter(x["uf"] for x in L).most_common(10)
rod = lambda: f'<div class="rodape"><span>Fonte: PNCP · consulta em {agora:%d/%m/%Y %H:%M} · confira o edital antes de participar</span><span class="npag"></span></div>'  # noqa: E731
kp = "".join(f'<div class="kpi" style="--c:{COR[k]}"><b>{sum(1 for x in L if x["cat"] == k)}</b><span>{e(NOME[k])}</span></div>' for k in ORD if any(x["cat"] == k for x in L) or k != "mensal")
capa = f'''<section class="pag capa"><div class="faixa"></div><img class="logo" src="{LOGO}" alt="DigitalGov">
<p class="eyebrow">BRASIL · SÓ LICITAÇÕES QUE AINDA VÃO ACONTECER</p><h1>{e(os.environ.get("TITULO1", "Licitações"))}<span>{e(os.environ.get("TITULO2", "abertas"))}</span></h1>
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
def motivo(x):
    m = []
    if x["v"]: m.append(brl(x["v"], True))
    if x["km"] is not None: m.append(f'{x["km"]} km de {BASE_NOME}')
    m.append(f'{x["dias"]} dias para preparar')
    if x["met"]: m.append(" · ".join(x["met"]))
    if x["vol"]: m.append(x["vol"])
    return " · ".join(m)


ouro_lin = "".join(f'''<div class="ouro-l" style="--c:{COR[x["cat"]]}"><b class="pos">{n}</b><div class="ouro-t"><p class="o-cid">{e(x["mun"])}/{e(x["uf"])} <span>· {e(NOME[x["cat"]])}</span></p>
<p class="o-org">{e(x["org"].title()[:80])} — {e(x["obj"][:120])}</p><p class="o-mot">{e(motivo(x))}</p></div>
<div class="ouro-d"><p class="rot">FECHA</p><p class="o-fe">{x["f"]:%d/%m}</p><p class="rot">NOTA</p><p class="o-nota">{x["nota"]}</p></div><div class="ouro-q">{qr(x["lp"])}</div></div>''' for n, x in enumerate(OURO, 1))
dourados = f'''<section class="pag ouro"><div class="faixa"></div><div class="topo"><img src="{LOGO}" alt="DigitalGov"><span>OS DOURADOS</span></div>
<h2 class="h-ouro">★ Os<span>dourados</span></h2><p class="ouro-sub">As {len(OURO)} melhores oportunidades de hoje pela nota DigitalGov: valor, tempo para preparar a proposta, distância de {e(BASE_NOME)}/{e(BASE_UF)}, métrica UST/PF/Sprint e foco em digitalização e software. Cada uma tem a ficha completa mais adiante (selo ★ Dourado).</p>
<div class="corpo-ouro">{ouro_lin}</div>{rod()}</section>'''
resumo = f'''<section class="pag"><div class="faixa"></div><div class="topo"><img src="{LOGO}" alt="DigitalGov"><span>RESUMO</span></div>
<h2>Resumo por<span>tipo de serviço</span></h2>{tipos}{rod()}</section>
<section class="pag"><div class="faixa"></div><div class="topo"><img src="{LOGO}" alt="DigitalGov"><span>RESUMO</span></div>
<div class="caixa"><p class="rot">QUANDO FECHAM AS PROPOSTAS</p>{barras}</div>
<div class="caixa"><p class="rot">MAIS PERTO DE {e(BASE_NOME.upper())}/{e(BASE_UF)} (LINHA RETA)</p><ul class="perto">{pertos}</ul></div>
<p style="font-size:8.5pt;color:#5A6380;margin-top:5mm">Editais do PNCP recebendo propostas. Fora: prazo vencido, suspensas, revogadas, compra de equipamentos, revenda de licenças (Microsoft, antivírus etc.), impressão. Data em vermelho = fecha em até 7 dias. O QR code de cada cartão abre o edital no PNCP.</p>{rod()}</section>'''
PAGINA = f'<section class="pag"><div class="faixa"></div><div class="topo"><img src="{LOGO}" alt="DigitalGov"><span class="secnum"></span></div><div class="corpo"></div>{rod()}</section>'
if TOP:
    pools = (f'<div class="pool" data-nome="AS MAIORES" data-cab="{e(f"""<div class="sec" style="--c:#C9A227"><h2>As {len(L)} maiores</h2><span>{ {"qtd": "ordem de quantidade", "mensal": "ordem de valor por mês"}.get(os.environ.get("ORDEM"), "ordem de valor") } · {brl(sum(x["v"] for x in L), True)}</span></div>""")}">'
             + "".join(card(x) for x in L) + "</div>")
else:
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
<style>{CSS}</style></head><body>{"" if os.environ.get("SO_FICHA") else capa + dourados + resumo}{pools}<template id="modelo">{PAGINA}</template>{JS}</body></html>'''
doc = doc.replace("#pool {", ".pool {")
open(saida, "w").write(doc)
print(f"{len(L)} licitações · {nit} itens · " + " · ".join(f"{NOME[k]}: {sum(1 for x in L if x['cat'] == k)}" for k in ORD))
