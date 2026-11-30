"""Fábrica de software: licitações abertas separadas pela MÉTRICA de cobrança (lida nos itens e no objeto):
Sprint/ágil, UST, Ponto de função, Hora técnica, Posto/alocação, Mensal fixo, Preço global.
Saídas: planilha com filtros, aba por métrica, preços por unidade, plano em sprints semanais e texto de WhatsApp.
Uso: python3 fab_metricas.py fab/cand.json fab/cache.json d29/ust/ultima.json saida.xlsx saida.txt"""
import json, re, statistics, sys, unicodedata, collections
from datetime import datetime, timedelta, timezone, date
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

cand, cache, ustf, OUT, TXT = sys.argv[1:6]
L = json.load(open(cand)); C = json.load(open(cache))
UT = {e["numero_controle_pncp"]: e for e in json.load(open(ustf))["licitacoes"]}
agora = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=3); AG = agora.strftime("%Y-%m-%dT%H:%M")
nm = lambda s: " ".join(re.sub(r"[^a-z0-9 ]", " ", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()).split())  # noqa: E731
limpo = lambda s: ILLEGAL_CHARACTERS_RE.sub("", s) if isinstance(s, str) else s  # noqa: E731

MET = [  # ordem = prioridade quando um item casa mais de uma
    ("Sprint / ágil", r"\bsprints?\b|pontos? de historia|story points?|\bscrum\b|\bsquads?\b|times? agil|equipes? agil|metodologia agil|desenvolvimento agil|metodos ageis|kanban|backlog|\bpbi\b|entregas? incrementa"),
    ("UST", r"\bust\b|\busts\b|unidades? de servicos? tecnicos?|unidade de servico de tecnologia"),
    ("Ponto de função", r"pontos? de funcao|\bapf\b|\bpfs?\b|\bpfa\b|ponto funcao"),
    ("Hora técnica", r"\bhst\b|\bh ?st\b|horas? (de )?(servicos? )?tecnic|homem ?hora|banco de horas|horas? de (desenvolvimento|consultoria|suporte|customizacao|programacao)|\bhora\b|\bhoras\b"),
    ("Posto / alocação", r"posto de trabalho|postos de servico|alocacao de (profissionais|mao de obra|equipe)|profissional alocado|dedicacao exclusiva|regime de dedicacao"),
    ("Mensal fixo", r"\bmes\b|\bmeses\b|\bmensal\b|mensalidade|\bmensais\b"),
]
RX = {k: re.compile(v) for k, v in MET}
DEVI = re.compile(r"desenvolv|software|sistema|aplica|fabrica|sustenta|manutenc|evolutiv|program|codific|teste|qualidade|arquitet|integra|dados|\bbi\b|portal|app|plataforma|ust|ponto|hora|sprint|scrum|agil|squad|servico tecnic|consultoria|analista|engenh")
UNID = {"Sprint / ágil": "sprint/ponto", "UST": "UST", "Ponto de função": "PF", "Hora técnica": "hora", "Posto / alocação": "posto/mês", "Mensal fixo": "mês", "Preço global": "serviço"}
FAIXA = {"UST": (15, 2500), "Ponto de função": (80, 4000), "Hora técnica": (25, 1500)}


def met_item(desc, un, info):
    t = nm(f"{desc} {info or ''}"); u = nm(un)
    for k, _ in MET:
        if k == "Mensal fixo":
            if re.search(r"^mes|mensal|meses", u):
                return k
            continue
        if k == "Hora técnica" and not (RX[k].search(u) or re.search(r"\bhst\b|horas? (de )?(servicos? )?tecnic|homem ?hora|banco de horas|horas? de (desenvolvimento|consultoria|suporte|customizacao|programacao)", t)):
            continue
        if RX[k].search(u) or RX[k].search(t):
            return k
    return "Preço global"


def link(c):
    m = re.match(r"(\d{14})-\d-0*(\d+)/(\d{4})", c); return f"https://pncp.gov.br/app/editais/{m.group(1)}/{m.group(3)}/{m.group(2)}"


LIC, ITS = [], []
for x in L:
    c, r = x["c"], x["r"]
    _, org, mun, uf, mod, v, sig, fim, obj, portal, ass, esf, ini = r
    m = re.match(r"(\d{14})-\d-0*(\d+)/(\d{4})", c); api = C.get(f"api:{m.group(1)}/{m.group(3)}/{m.group(2)}") or {}
    fim = (api.get("dataEncerramentoProposta") or fim or "")[:16]
    if not fim or fim <= AG:
        continue
    obj = " ".join((api.get("objetoCompra") or obj or "").split()); o = nm(obj)
    it = C.get("it:" + c) or []
    mets, q = collections.Counter(), collections.defaultdict(float); itl = []
    for i in it:
        d = " ".join((i[1] or "").split())
        if not DEVI.search(nm(d + " " + (i[7] or ""))):
            continue
        k = met_item(d, i[3], i[7]); itl.append((i, k)); mets[k] += 1
        if i[2]:
            q[k] += i[2]
    om = [k for k, _ in MET if k not in ("Mensal fixo", "Hora técnica") and RX[k].search(o)]
    if re.search(r"\bhst\b|horas? (de )?(servicos? )?tecnic|banco de horas|homem ?hora", o):
        om.append("Hora técnica")
    u = UT.get(c) or {}; vol = u.get("vol") or {}
    for k_, mk in (("ust", "UST"), ("ust_doc", "UST"), ("pf", "Ponto de função"), ("pf_doc", "Ponto de função"), ("hora", "Hora técnica")):
        if vol.get(k_) and not q.get(mk):
            q[mk] = vol[k_]; om.append(mk)
    todas = list(dict.fromkeys([k for k, _ in mets.most_common() if k != "Preço global"] + om))
    if not todas and not itl:
        continue
    if not todas:
        todas = ["Preço global"]
    # só fábrica/desenvolvimento/sustentação de verdade: precisa de métrica de esforço OU objeto de desenvolvimento
    if todas == ["Preço global"] and not re.search(r"fabrica de software|desenvolvimento (de |do )?(software|sistemas|aplicativ|solucoes|portal|plataforma)|sustentacao", o):
        continue
    if todas == ["Mensal fixo"] and not re.search(r"desenvolvimento|fabrica|sustentacao|manutencao evolutiva", o):
        continue
    TI = r"software|sistemas? (de informac|informatiz|web|corporativ|legad)|sistemas?\b.{0,30}(gestao|informac)|tecnologia da informacao|\bti\b|\btic\b|desenvolvimento de (sistemas|software|aplicac|solucoes)|aplicativ|programacao de (sistemas|computador)|banco de dados|ciencia de dados|portal (web|institucional|da transparencia)|plataforma digital|\bust\b|pontos? de funcao|fabrica de software|devops|business intelligence|inteligencia artificial|transformacao digital|governo digital|servicos? digitais"
    if not re.search(TI, o) and not any(re.search(TI, nm(i[1] or "")) for i, _ in itl):
        continue
    vv = v if v and v < 2e9 else 0
    pu = {}
    for i, k in itl:
        if k in FAIXA and i[4] and FAIXA[k][0] <= i[4] <= FAIXA[k][1]:
            pu.setdefault(k, []).append(i[4])
    tam = "GRANDE" if q.get("UST", 0) >= 10000 or q.get("Ponto de função", 0) >= 2000 or q.get("Hora técnica", 0) >= 10000 or vv >= 1e7 else "MÉDIA" if q.get("UST", 0) >= 1000 or q.get("Ponto de função", 0) >= 300 or q.get("Hora técnica", 0) >= 2000 or vv >= 1e6 else "PEQUENA"
    f = datetime.strptime(fim, "%Y-%m-%dT%H:%M")
    LIC.append(dict(c=c, org=org, mun=mun, uf=uf, mod=mod, v=v, vv=vv, sig=sig or api.get("orcamentoSigilosoDescricao", "").lower().startswith("sigil"), fim=fim, f=f, dias=(f.date() - agora.date()).days,
                    obj=obj, portal=portal or api.get("usuarioNome") or "", lo=api.get("linkSistemaOrigem") or u.get("link_origem") or "", srp=bool(api.get("srp")),
                    mets=todas, prim=todas[0], q=dict(q), pu={k: statistics.median(v_) for k, v_ in pu.items()}, tam=tam, nota=u.get("nota") or 0, nit=len(itl)))
    for i, k in itl:
        ITS.append(dict(c=c, org=org, uf=uf, mun=mun, fim=fim, item=i[0], desc=" ".join((i[1] or "").split()), met=k, q=i[2], un=i[3], vu=i[4], vt=i[5], sig=i[6]))
ORD = [k for k, _ in MET] + ["Preço global"]
LIC.sort(key=lambda x: (ORD.index(x["prim"]), -x["nota"], -x["vv"]))

# ---------------- planilha
AZ = "1F3A5F"; H = Font(bold=True, color="FFFFFF"); HF = PatternFill("solid", fgColor=AZ); Bs = Side(style="thin", color="D0D5DD"); BD = Border(left=Bs, right=Bs, top=Bs, bottom=Bs)
COR_M = {"Sprint / ágil": "EDE9FE", "UST": "DBEAFE", "Ponto de função": "DCFAE6", "Hora técnica": "FEF0C7", "Posto / alocação": "FCE7F3", "Mensal fixo": "E0F2FE", "Preço global": "F2F4F7"}
def st(d): return ("URGENTE", "FDE2E1", "B42318") if d <= 2 else ("ESTA SEMANA", "FEF0C7", "B54708") if d <= 7 else ("NO PRAZO", "DCFAE6", "067647")
def cab(ws, row, cols, w):
    for j, t in enumerate(cols, 1):
        x = ws.cell(row=row, column=j, value=t); x.font = H; x.fill = HF; x.alignment = Alignment(wrap_text=True, vertical="center"); x.border = BD
    for j, x in enumerate(w, 1): ws.column_dimensions[get_column_letter(j)].width = x
def tit(ws, a, b):
    ws["A1"] = a; ws["A1"].font = Font(bold=True, size=15, color=AZ); ws["A2"] = b; ws["A2"].font = Font(italic=True, color="667085")
BRL = '"R$" #,##0.00'; NUM = '#,##0'
dt = lambda f: f.strftime("%d/%m/%Y %H:%M")  # noqa: E731
wb = Workbook(); ws = wb.active; ws.title = "Resumo"
tit(ws, "Fábrica de software · licitações abertas por métrica", f"PNCP, {agora:%d/%m/%Y %H:%M}. Métrica lida nos itens e no objeto de cada edital (e no volume lido no edital pela busca de UST). Só prazo aberto.")
cab(ws, 4, ["Métrica", "Licitações (métrica principal)", "Licitações que usam", "Soma estimada (principal)", "Volume somado", "Unidade", "Preço unitário mediana", "Menor", "Maior", "Itens com preço"], [22, 14, 14, 20, 16, 12, 18, 14, 14, 12])
r = 5
for k in ORD:
    xs = [x for x in LIC if x["prim"] == k]; us = [x for x in LIC if k in x["mets"]]
    pr = [i["vu"] for i in ITS if i["met"] == k and i["vu"] and (k not in FAIXA or FAIXA[k][0] <= i["vu"] <= FAIXA[k][1])]
    vals = [k, len(xs), len(us), sum(x["vv"] for x in xs), sum(x["q"].get(k, 0) for x in us) or None, UNID[k], statistics.median(pr) if pr else None, min(pr) if pr else None, max(pr) if pr else None, len(pr)]
    for j, val in enumerate(vals, 1):
        c_ = ws.cell(row=r, column=j, value=val); c_.border = BD
        if j in (4, 7, 8, 9): c_.number_format = BRL
        if j == 5: c_.number_format = NUM
    ws.cell(row=r, column=1).fill = PatternFill("solid", fgColor=COR_M[k]); ws.cell(row=r, column=1).font = Font(bold=True); r += 1
r += 1; ws.cell(row=r, column=1, value="TAMANHO (intensidade)").font = Font(bold=True, color=AZ); r += 1
for t_, d_ in (("GRANDE", "≥ 10 mil UST, ≥ 2 mil PF, ≥ 10 mil horas ou ≥ R$ 10 mi"), ("MÉDIA", "≥ 1 mil UST, ≥ 300 PF, ≥ 2 mil horas ou ≥ R$ 1 mi"), ("PEQUENA", "abaixo disso")):
    ws.cell(row=r, column=1, value=t_).font = Font(bold=True); ws.cell(row=r, column=2, value=sum(1 for x in LIC if x["tam"] == t_)); ws.cell(row=r, column=3, value=d_); r += 1
r += 1
for lab, (t_, fc, tc) in [("URGENTE · até 2 dias", st(0)), ("ESTA SEMANA · até 7 dias", st(5)), ("NO PRAZO · mais de 7 dias", st(30))]:
    c_ = ws.cell(row=r, column=1, value=lab); c_.fill = PatternFill("solid", fgColor=fc); c_.font = Font(bold=True, color=tc); r += 1
COLS = ["Prazo", "Encerra", "UF", "Município", "Órgão", "Métrica principal", "Todas as métricas", "Tamanho", "Nota busca", "UST", "PF", "Horas", "Sprints/pontos", "R$/UST", "R$/PF", "R$/hora", "Valor estimado", "Modalidade", "SRP", "Portal", "Objeto", "Edital PNCP", "Disputa"]
W = [13, 17, 5, 18, 32, 18, 30, 10, 9, 11, 9, 11, 11, 11, 11, 11, 16, 18, 6, 22, 70, 44, 40]
def linha(ws, k, x):
    s, fc, tc = st(x["dias"]); q = x["q"]; pu = x["pu"]
    v = [s, dt(x["f"]), x["uf"], x["mun"], x["org"], x["prim"], ", ".join(x["mets"]), x["tam"], x["nota"] or None, q.get("UST"), q.get("Ponto de função"), q.get("Hora técnica"), q.get("Sprint / ágil"),
         pu.get("UST"), pu.get("Ponto de função"), pu.get("Hora técnica"), "sigiloso" if x["sig"] and not x["vv"] else (x["vv"] or None), x["mod"], "sim" if x["srp"] else "", x["portal"], limpo(x["obj"][:500]), link(x["c"]), x["lo"]]
    for j, val in enumerate(v, 1):
        c_ = ws.cell(row=k, column=j, value=val); c_.border = BD; c_.alignment = Alignment(vertical="top", wrap_text=j in (7, 21))
        if j in (10, 11, 12, 13): c_.number_format = NUM
        if j in (14, 15, 16) or (j == 17 and not isinstance(val, str)): c_.number_format = BRL
        if j in (22, 23) and val: c_.hyperlink = val; c_.font = Font(color="1D4ED8", underline="single")
    c_ = ws.cell(row=k, column=1); c_.fill = PatternFill("solid", fgColor=fc); c_.font = Font(bold=True, color=tc)
    ws.cell(row=k, column=6).fill = PatternFill("solid", fgColor=COR_M[x["prim"]])
ws = wb.create_sheet("Licitações"); tit(ws, "Todas as licitações de fábrica de software abertas", "Filtre por Métrica principal, Todas as métricas, Tamanho, UF ou Prazo (setinha no cabeçalho).")
cab(ws, 4, COLS, W)
for k, x in enumerate(LIC, 5): linha(ws, k, x)
ws.auto_filter.ref = f"A4:{get_column_letter(len(COLS))}{4 + len(LIC)}"; ws.freeze_panes = "F5"
for m_ in ORD:
    xs = sorted([x for x in LIC if m_ in x["mets"]], key=lambda x: (-x["q"].get(m_, 0), -x["vv"]))
    if not xs: continue
    w = wb.create_sheet(m_.replace(" / ", "-")[:28]); tit(w, f"{m_} · {len(xs)} licitações abertas", f"Ordem: maior volume em {UNID[m_]} e depois maior valor. Inclui as que usam {m_} junto com outra métrica.")
    cab(w, 4, COLS, W)
    for k, x in enumerate(xs, 5): linha(w, k, x)
    w.auto_filter.ref = f"A4:{get_column_letter(len(COLS))}{4 + len(xs)}"; w.freeze_panes = "F5"
ws = wb.create_sheet("Itens"); tit(ws, "Itens de fábrica de software (métrica por item)", "Uma linha por item. Filtre por Métrica para comparar preço por unidade.")
cab(ws, 4, ["Métrica", "UF", "Município", "Órgão", "Encerra", "Item", "Descrição", "Qtd", "Unidade", "Preço unit. estimado", "Total estimado", "Edital PNCP"], [18, 5, 18, 30, 17, 6, 70, 11, 12, 16, 16, 44])
ITS.sort(key=lambda i: (ORD.index(i["met"]), i["uf"]))
for k, i in enumerate(ITS, 5):
    for j, val in enumerate([i["met"], i["uf"], i["mun"], i["org"], i["fim"][8:10] + "/" + i["fim"][5:7] + "/" + i["fim"][:4] + " " + i["fim"][11:16], i["item"], limpo(i["desc"][:300]), i["q"], i["un"],
                             None if i["sig"] else i["vu"], None if i["sig"] else i["vt"], link(i["c"])], 1):
        c_ = ws.cell(row=k, column=j, value=val); c_.border = BD
        if j in (10, 11): c_.number_format = BRL
        if j == 8: c_.number_format = NUM
        if j == 12: c_.hyperlink = val; c_.font = Font(color="1D4ED8", underline="single")
    ws.cell(row=k, column=1).fill = PatternFill("solid", fgColor=COR_M[i["met"]])
ws.auto_filter.ref = f"A4:L{4 + len(ITS)}"; ws.freeze_panes = "B5"
# plano em sprints semanais
ws = wb.create_sheet("Plano em sprints"); tit(ws, "Plano em sprints semanais para disputar", "Cada sprint = semana de encerramento. Status e tarefas para marcar.")
hoje = agora.date(); s0 = hoje + timedelta(days=6 - hoje.weekday())
SPR = [("Sprint 0", hoje, s0), ("Sprint 1", s0 + timedelta(1), s0 + timedelta(7)), ("Sprint 2", s0 + timedelta(8), s0 + timedelta(14)), ("Sprint 3", s0 + timedelta(15), s0 + timedelta(21)), ("Sprint 4", s0 + timedelta(22), date(hoje.year, 12, 31)), ("Contínuo · 2027", date(hoje.year + 1, 1, 1), date(2031, 1, 1))]
def spr(d):
    for n_, a, b in SPR:
        if a <= d <= b: return n_
    return SPR[-1][0]
TAR = ["Ler edital/TR e catálogo de serviços", "Conferir métrica (UST/PF/hora/sprint) e fator de ajuste", "Montar preço por unidade", "Atestados técnicos (volume)", "Documentos de habilitação", "Cadastro no portal", "Enviar proposta", "Lances/negociação", "Resultado"]
cab(ws, 4, ["Sprint", "Encerra", "Órgão", "UF", "Métrica", "Volume", "Valor", "Tamanho", "Edital PNCP", "Status", "Responsável"] + TAR, [16, 17, 32, 5, 18, 16, 16, 10, 44, 16, 14] + [11] * len(TAR))
dv = DataValidation(type="list", formula1='"A fazer,Em andamento,Proposta enviada,Ganhou,Perdeu,Desistiu"', allow_blank=True); ws.add_data_validation(dv)
ck = DataValidation(type="list", formula1='"☐,☑"', allow_blank=True); ws.add_data_validation(ck)
PL = sorted(LIC, key=lambda x: (x["f"], -x["vv"]))
for k, x in enumerate(PL, 5):
    vol = " · ".join(f"{x['q'][m_]:,.0f} {UNID[m_]}".replace(",", ".") for m_ in ("UST", "Ponto de função", "Hora técnica", "Sprint / ágil") if x["q"].get(m_))
    for j, val in enumerate([spr(x["f"].date()), dt(x["f"]), x["org"], x["uf"], x["prim"], vol, x["vv"] or None, x["tam"], link(x["c"]), "A fazer", ""] + ["☐"] * len(TAR), 1):
        c_ = ws.cell(row=k, column=j, value=val); c_.border = BD
        if j == 7: c_.number_format = '"R$" #,##0'
        if j == 9: c_.hyperlink = val; c_.font = Font(color="1D4ED8", underline="single")
    dv.add(ws.cell(row=k, column=10))
    for j in range(12, 12 + len(TAR)): ck.add(ws.cell(row=k, column=j))
ws.auto_filter.ref = f"A4:{get_column_letter(11 + len(TAR))}{4 + len(PL)}"; ws.freeze_panes = "D5"
wb.save(OUT)

# ---------------- WhatsApp
def mi(v):
    if not v: return "não divulgado"
    return f"R$ {v/1e6:.2f} mi".replace(".", ",") if v >= 1e6 else f"R$ {v/1e3:.0f} mil"
SEM = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]
t = [f"*💻 FÁBRICA DE SOFTWARE · LICITAÇÕES ABERTAS POR MÉTRICA · {agora:%d/%m/%Y}*", f"PNCP · {len(LIC)} abertas · métrica lida nos itens e no objeto de cada edital. ⚠️ = encerra em até 2 dias.", "",
     "*📊 Resumo por métrica* (principal / usam · preço mediano por unidade)"]
for k in ORD:
    pr = [i["vu"] for i in ITS if i["met"] == k and i["vu"] and (k not in FAIXA or FAIXA[k][0] <= i["vu"] <= FAIXA[k][1])]
    t.append(f"• *{k}*: {sum(1 for x in LIC if x['prim'] == k)} / {sum(1 for x in LIC if k in x['mets'])}" + (f" · R$ {statistics.median(pr):,.2f}/{UNID[k]}".replace(",", "X").replace(".", ",").replace("X", ".") if pr and k in FAIXA else ""))
for k in ORD:
    xs = sorted([x for x in LIC if k in x["mets"]], key=lambda x: (-x["q"].get(k, 0), -x["vv"]))[:8]
    if not xs: continue
    t.append(f"\n━━━━━━━━━━━━━━━━\n*{'🏃' if k.startswith('Sprint') else '📐'} {k.upper()}* ({sum(1 for x in LIC if k in x['mets'])} abertas)")
    for n_, x in enumerate(xs, 1):
        vol = " · ".join(f"{x['q'][m_]:,.0f} {UNID[m_]}".replace(",", ".") for m_ in ("UST", "Ponto de função", "Hora técnica", "Sprint / ágil") if x["q"].get(m_))
        pu = " · ".join(f"R$ {x['pu'][m_]:,.2f}/{UNID[m_]}".replace(",", "X").replace(".", ",").replace("X", ".") for m_ in x["pu"])
        t.append(f"\n*{n_}. {x['org'].title()}* ({x['mun']}/{x['uf']}) · {x['tam']}\n{x['obj'][:150]}{'…' if len(x['obj']) > 150 else ''}\n💰 *{'sigiloso' if x['sig'] and not x['vv'] else mi(x['vv'])}*"
                 + (f" · 📦 *{vol}*" if vol else "") + (f" · 💲 {pu}" if pu else "") + f"\n📐 {', '.join(x['mets'])}\n📅 {SEM[x['f'].weekday()]} {x['f']:%d/%m %H:%M}{' ⚠️' if x['dias'] <= 2 else ''} · {x['mod']}\n🔗 {link(x['c'])}")
open(TXT, "w").write("\n".join(t))
print(f"{len(LIC)} licitações, {len(ITS)} itens"); print(collections.Counter(x["prim"] for x in LIC)); print(collections.Counter(m_ for x in LIC for m_ in x["mets"])); print(collections.Counter(x["tam"] for x in LIC))
