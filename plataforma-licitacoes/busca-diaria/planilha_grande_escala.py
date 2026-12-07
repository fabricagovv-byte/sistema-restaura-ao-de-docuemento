"""Planilha "grande escala": todas as licitações abertas das palavras-chave (mensagens.json da varredura_rapida.py),
com TODOS os itens (relidos do PNCP, sem corte), resumo por palavra-chave, aba só das grandes e aba de notícias.
Uso: python3 planilha_grande_escala.py mensagens.json SAIDA.xlsx [noticias.json] [controle_pncp_extra ...]
  noticias.json: lista de {"data","fonte","titulo","resumo","link"} (só links verificáveis)."""
import json, re, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

MSG, OUT = sys.argv[1], sys.argv[2]
NOT = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3].endswith(".json") else None
EXTRA = [a for a in sys.argv[3:] if re.match(r"\d{14}-1-\d{6}/\d{4}$", a)]
API = "https://pncp.gov.br/api"
GRANDE = 1_000_000
ESCALA = re.compile(r"\b(ust|ponto|pf|hora|hst|sprint|folha|fls|p[aá]gina|imagem|documento|caixa|metro|usu[aá]rio|licen)", re.I)


def get(u):
    for _ in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "busca-licitacoes"}), timeout=60) as r:
                return json.load(r)
        except Exception:
            pass
    return None


def partes(c):
    cnpj, resto = c.split("-1-")
    seq, ano = resto.split("/")
    return cnpj, ano, int(seq)


def itens(c):
    cnpj, ano, seq = partes(c)
    out, p = [], 1
    while True:
        d = get(f"{API}/pncp/v1/orgaos/{cnpj}/compras/{ano}/{seq}/itens?pagina={p}&tamanhoPagina=500")
        if not d:
            break
        out += d
        if len(d) < 500:
            break
        p += 1
    return c, out


def extra(c):
    cnpj, ano, seq = partes(c)
    r = get(f"{API}/consulta/v1/orgaos/{cnpj}/compras/{ano}/{seq}")
    if not r:
        return None
    u = r.get("unidadeOrgao") or {}
    return c, dict(lp=f"https://pncp.gov.br/app/editais/{cnpj}/{ano}/{seq}", ld=r.get("linkSistemaOrigem") or "", mun=u.get("municipioNome"), uf=u.get("ufSigla"),
                   org=(r.get("orgaoEntidade") or {}).get("razaoSocial"), mod=r.get("modalidadeNome"), num=r.get("numeroCompra"), disp=r.get("modoDisputaNome"),
                   srp=r.get("srp"), proc=r.get("processo"), v=r.get("valorTotalEstimado"), cat="Incluída à parte", ab=(r.get("dataAberturaProposta") or "")[:16],
                   fe=(r.get("dataEncerramentoProposta") or "")[:16], km=None, plat="", obj=r.get("objetoCompra"), m=[])


d = json.load(open(MSG))
REG = d["reg"]
PAL = {}
for nome, cs in d["palavras"]:
    for c in cs:
        PAL.setdefault(c, []).append(nome)
with ThreadPoolExecutor(8) as ex:
    for res in ex.map(extra, [c for c in EXTRA if c not in REG]):
        if res:
            REG[res[0]] = res[1]
            PAL.setdefault(res[0], []).append("Incluída à parte (já analisada)")
    IT = dict(ex.map(itens, list(REG)))

limpa = lambda s: ILLEGAL_CHARACTERS_RE.sub("", s) if isinstance(s, str) else s  # noqa: E731
dt = lambda s: (s or "")[8:10] + "/" + (s or "")[5:7] + "/" + (s or "")[:4] + " " + (s or "")[11:16] if s else ""  # noqa: E731
ordem = sorted(REG, key=lambda c: -(REG[c].get("v") or 0))

wb = Workbook()
H = Font(bold=True, color="FFFFFF"); F = PatternFill("solid", fgColor="1F4E78"); G = PatternFill("solid", fgColor="E2EFDA")


def aba(ws, cab, linhas, larg):
    ws.append(cab)
    for c in ws[1]:
        c.font, c.fill, c.alignment = H, F, Alignment(wrap_text=True, vertical="center")
    for l in linhas:
        ws.append([limpa(x) for x in l])
    for i, w in enumerate(larg, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions


def maior(c):
    its = sorted(IT.get(c) or [], key=lambda i: -(i.get("valorTotal") or 0))
    if not its:
        return ""
    i = its[0]
    return f"{i.get('quantidade') or 0:,.0f} {i.get('unidadeMedida') or ''} — {' '.join((i.get('descricao') or '').split())[:120]}".replace(",", ".")


def lin(c):
    x = REG[c]
    escala = [f"{(i.get('quantidade') or 0):,.0f} {i.get('unidadeMedida')}".replace(",", ".") for i in IT.get(c) or []
              if (i.get("quantidade") or 0) >= 1000 and ESCALA.search(f"{i.get('unidadeMedida')} {i.get('descricao')}")]
    return ["; ".join(PAL.get(c, [])), x.get("cat"), x.get("org"), f"{x.get('mun')}/{x.get('uf')}", x.get("km"), f"{x.get('mod')} nº {x.get('num')}",
            x.get("disp"), "Sim" if x.get("srp") else "Não", x.get("v") or None, dt(x.get("ab")), dt(x.get("fe")), x.get("plat"), x.get("obj"),
            len(IT.get(c) or []), maior(c), "; ".join(escala[:6]), ", ".join(x.get("m") or []), x.get("lp"), x.get("ld"), c]


CAB = ["Palavras-chave", "Categoria", "Órgão", "Município/UF", "km de Alvorada", "Modalidade", "Disputa", "SRP", "Valor estimado (R$)", "Abre", "Fecha",
       "Plataforma", "Objeto", "Nº itens", "Maior item (qtd, unid., descrição)", "Quantidades em grande escala (≥1.000)", "Métricas", "Edital PNCP", "Disputa/origem", "Controle PNCP"]
LARG = [26, 16, 34, 20, 9, 24, 13, 6, 16, 16, 16, 18, 70, 8, 60, 40, 14, 45, 45, 28]

ws = wb.active; ws.title = "Resumo por palavra"
res = []
for nome, _ in d["palavras"] + [["Incluída à parte (já analisada)", []]]:
    cs = [c for c in REG if nome in PAL.get(c, [])]
    if cs:
        res.append([nome, len(cs), sum(REG[c].get("v") or 0 for c in cs), sum(1 for c in cs if (REG[c].get("v") or 0) >= GRANDE),
                    max(cs, key=lambda c: REG[c].get("v") or 0) and REG[max(cs, key=lambda c: REG[c].get("v") or 0)].get("mun")])
res.sort(key=lambda r: -r[2])
aba(ws, ["Palavra-chave", "Licitações abertas", "Soma estimada (R$)", f"≥ R$ {GRANDE/1e6:.0f} mi", "Maior (município)"], res, [36, 12, 20, 12, 26])
ws.append([]); ws.append([f"Gerado: {d['gerado']} · Fonte: PNCP (licitações recebendo proposta) · {len(REG)} licitações · {sum(len(v or []) for v in IT.values())} itens"])

aba(wb.create_sheet("Grande escala"), CAB, [lin(c) for c in ordem if (REG[c].get("v") or 0) >= GRANDE or lin(c)[15]], LARG)
aba(wb.create_sheet("Todas as licitações"), CAB, [lin(c) for c in ordem], LARG)
L = []
for c in ordem:
    x = REG[c]
    for i in sorted(IT.get(c) or [], key=lambda i: i.get("numeroItem") or 0):
        L.append([f"{x.get('mun')}/{x.get('uf')}", x.get("org"), x.get("v") or None, dt(x.get("fe")), "; ".join(PAL.get(c, [])), i.get("numeroItem"),
                  " ".join((i.get("descricao") or "").split()), i.get("quantidade"), i.get("unidadeMedida"), i.get("valorUnitarioEstimado"), i.get("valorTotal"),
                  "Sigiloso" if i.get("orcamentoSigiloso") else "", x.get("lp")])
aba(wb.create_sheet("Todos os itens"), ["Município/UF", "Órgão", "Valor da licitação (R$)", "Fecha", "Palavras-chave", "Item", "Descrição completa", "Quantidade",
                                        "Unidade", "Valor unitário (R$)", "Valor total (R$)", "Orçamento", "Edital PNCP"], L, [20, 30, 16, 16, 24, 6, 90, 12, 14, 14, 16, 10, 45])
if NOT:
    N = json.load(open(NOT))
    aba(wb.create_sheet("Notícias e pré-editais"), ["Data", "Fonte", "Título", "Resumo", "Link"], [[n.get("data"), n.get("fonte"), n.get("titulo"), n.get("resumo"), n.get("link")] for n in N], [12, 22, 50, 80, 60])
for w in wb.worksheets:
    for row in w.iter_rows(min_row=2):
        for cel in row:
            if isinstance(cel.value, float) and cel.column_letter in "CIJKS" and w.title != "Resumo por palavra" or (w.title == "Resumo por palavra" and cel.column == 3):
                cel.number_format = "#,##0.00"
    for row in w.iter_rows(min_row=2):
        if w.title in ("Grande escala", "Todas as licitações") and (row[8].value or 0) >= GRANDE:
            for cel in row[:5]:
                cel.fill = G
wb.save(OUT)
print(OUT, len(REG), "licitações", len(L), "itens", sum(1 for c in REG if (REG[c].get('v') or 0) >= GRANDE), "≥ R$1 mi")
