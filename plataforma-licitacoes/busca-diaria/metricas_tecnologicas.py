"""Métricas tecnológicas (UST, PF, sprint, horas técnicas, nuvem, chamados, fixo mensal, licenças, páginas) em todos os itens lidos.
Uso: python3 metricas.py tabelas_itens.json consult1.json,consult2.json,... SAIDA.xlsx DATA_MIN"""
import json, re, sys, unicodedata
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE as ILL
nm = lambda s: unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
cl = lambda s: ILL.sub(" ", " ".join((s or "").split()))
HOJE = sys.argv[4]; B = {}
T = json.load(open(sys.argv[1]))
for c, r in T["reg"].items():
    B[c] = dict(mun=r["mun"], uf=r["uf"], org=r["org"], mod=r.get("mod") or "", v=r["v"] or 0, fe=r["fe"], obj=r["obj"], lp=r["lp"],
                it=[[i.get("numeroItem"), i.get("descricao"), i.get("unidadeMedida"), i.get("quantidade"), i.get("valorUnitarioEstimado"), i.get("valorTotal")] for i in T["itens"].get(c) or []])
for f in sys.argv[2].split(","):
    D = json.load(open(f))
    for c, r in D["reg"].items():
        m = re.match(r"(\d{14})-\d-0*(\d+)/(\d{4})", c)
        B[c] = dict(mun=r[2], uf=r[3], org=r[1], mod=r[4], v=r[5] or 0, fe=r[7], obj=r[8], lp=f"https://pncp.gov.br/app/editais/{m[1]}/{m[3]}/{int(m[2])}" if m else "", it=D["itens"].get(c) or [])
B = {c: b for c, b in B.items() if (b["fe"] or "") >= HOJE}
TI = r"software|sistemas? (de|informatiz|web|legado|integrad)|tecnologia da informacao|\bti\b|\btic\b|desenvolviment[oa] de (software|sistema|aplica|funcionalidade)|programador|desenvolvedor|analista de (sistema|ti|dados|suporte|requisito|negocio|teste)|banco de dados|nuvem|cloud|service desk|seguranca da informacao|ciencia de dados|\bbi\b|arquitet[oa] de (software|solu|dados)|customizac|integrac[a-z]* (de|entre|com) (sistema|software|api)|implantacao (de|do) (sistema|software)|licen[cs]a de (uso|software)|consultoria (em|de) (ti|tecnologia)|hora tecnica|horas tecnicas"
TI_VELHO = r"software|sistemas?|tecnologia|informac|\bti\b|\btic\b|desenvolv|program|aplicativ|banco de dados|nuvem|cloud|portal|plataforma|digital|suporte tecnico|service desk|infraestrutura de ti|rede|seguranca da informacao|dados|\bbi\b|analista|arquitet|customiza|integrac|implanta|licen"
NEG = r"medic|plantao|plantonista|enfermag|saude|odontolog|fisioterap|psicolog|veicul|hidrojat|desobstru|engenharia|obra|eletric|impress|outsourcing|copia|franquia|monocrom|colorid|refrigera|climatiz"
EQ = r"impressora|multifuncional|scanner|digitalizador|mesa digitaliz|notebook|computador|monitor|tablet|nobreak|projetor|camera"
MET = [("UST", r"\bust\b|\busts\b|unidades? de servicos? tecnicos?|unidade de servico de tecnologia", 0),
       ("Ponto de função", r"pontos? de funcao|\bpf\b|\bpfs\b", 0),
       ("Sprint", r"\bsprints?\b", 0),
       ("Nuvem (USN/créditos)", r"\busn\b|unidades? de servicos? (de|em) nuvem|creditos? (de )?nuvem|\bucn\b", 0),
       ("Horas técnicas de TI", r"\bhst\b|horas?|\bhr\b|\bh\b|homem.?hora", 1),
       ("Chamados/tickets", r"chamados?|tickets?|atendimentos? (remoto|tecnico)|ordens? de servico", 1),
       ("Fixo mensal de TI", r"\bmes\b|\bmeses\b|mensal|mensalidade|\bmensais\b", 1),
       ("Licenças/usuários", r"licen|usuarios?|\bacessos?\b|assinatura|subscri", 1),
       ("Digitalização (páginas/imagens)", r"milheiro|paginas?|imagens?|folhas?|laudas?|faces?|documentos? digitaliz", 2)]
def met(b, i):
    u, d, o = nm(i[2]), nm(i[1]), nm(b["obj"])
    if re.search(EQ, d) or re.search(NEG, d): return None
    for n, rx, tipo in MET:
        if tipo == 0 and (re.search(rx, u) or re.search(rx, d[:160])): return n
        if tipo == 1 and re.search(rx, u) and re.search(TI, d): return n
        if tipo == 2 and ((re.search(rx, u) and re.search(r"digitaliz|microfilm|\bged\b|document", d + " " + o)) or re.search(r"digitalizacao|microfilmagem|indexacao de documento", d[:160])): return n
    return None
L = [(met(b, i), i, c) for c, b in B.items() for i in b["it"]]
L = [x for x in L if x[0] and (x[1][3] or 0) > 0]
lic = {}
for n, i, c in L: lic.setdefault(c, {}).setdefault(n, [0, 0]); lic[c][n][0] += i[3] or 0; lic[c][n][1] += i[5] or 0
print(len(B), "licitações abertas lidas;", len(lic), "com métrica tecnológica;", len(L), "itens")
for n, *_ in MET: print(f"  {n}: {sum(1 for x in L if x[0] == n)} itens em {sum(1 for c in lic if n in lic[c])} licitações; soma {sum(x[1][3] for x in L if x[0] == n):,.0f}")
dt = lambda s: f"{s[8:10]}/{s[5:7]}/{s[:4]}" if s else ""
wb = Workbook(); azul = PatternFill("solid", fgColor="1F5F8B"); cz = PatternFill("solid", fgColor="EEF2F6"); br = Font(bold=True, color="FFFFFF")
def cab(ws, H, W):
    ws.append(H)
    for x in ws[ws.max_row]: x.font = br; x.fill = azul; x.alignment = Alignment(wrap_text=True, vertical="center")
    for k, w in enumerate(W, 1): ws.column_dimensions[get_column_letter(k)].width = w
    ws.freeze_panes = "A2"
def fmt(ws, cols):
    for col, f in cols: ws.cell(ws.max_row, col).number_format = f
# 1) por licitação
a = wb.active; a.title = "Por licitação"
NM = [n for n, *_ in MET]
cab(a, ["Município/UF", "Órgão", "Modalidade", "Valor estimado (R$)", "Fecha", "Objeto"] + [f"{n} (qtd)" for n in NM] + ["Edital (PNCP)"], [22, 32, 16, 16, 11, 60] + [12] * len(NM) + [46])
for k, c in enumerate(sorted(lic, key=lambda c: -(B[c]["v"] or sum(i[5] or 0 for i in B[c]["it"])))):
    b = B[c]; v = b["v"] or sum(i[5] or 0 for i in b["it"])
    a.append([f"{b['mun']}/{b['uf']}", cl(b["org"]), b["mod"], v or None, dt(b["fe"]), cl(b["obj"])[:500]] + [lic[c][n][0] if n in lic[c] else None for n in NM] + [b["lp"]])
    fmt(a, [(4, '#,##0.00')] + [(7 + j, '#,##0') for j in range(len(NM))]); a.cell(a.max_row, 6).alignment = Alignment(wrap_text=True, vertical="top")
    if k % 2: [setattr(x, "fill", cz) for x in a[a.max_row]]
a.auto_filter.ref = a.dimensions
# 2) ranking por métrica (todas as quantidades)
r = wb.create_sheet("Ranking de quantidades")
cab(r, ["Métrica", "Posição", "Quantidade", "Unidade", "Serviço (descrição do item)", "Valor unitário (R$)", "Valor total do item (R$)", "Município/UF", "Órgão", "Modalidade", "Fecha", "Edital (PNCP)"], [24, 8, 13, 14, 70, 15, 17, 22, 32, 16, 11, 46])
for n in NM:
    for p, (_, i, c) in enumerate(sorted([x for x in L if x[0] == n], key=lambda x: -x[1][3]), 1):
        b = B[c]; r.append([n, p, i[3], cl(i[2]), cl(i[1])[:400], i[4], i[5], f"{b['mun']}/{b['uf']}", cl(b["org"]), b["mod"], dt(b["fe"]), b["lp"]])
        fmt(r, [(3, '#,##0.##'), (6, '#,##0.00'), (7, '#,##0.00')]); r.cell(r.max_row, 5).alignment = Alignment(wrap_text=True, vertical="top")
r.auto_filter.ref = r.dimensions
# 3) tabela completa de itens dessas licitações
t = wb.create_sheet("Tabela de itens")
cab(t, ["Município/UF", "Órgão", "Fecha", "Item", "Métrica", "Descrição", "Unidade", "Quantidade", "Valor unitário (R$)", "Valor total (R$)", "Edital (PNCP)"], [22, 32, 11, 6, 20, 70, 14, 12, 15, 16, 46])
for k, c in enumerate(sorted(lic, key=lambda c: -(B[c]["v"] or 0))):
    b = B[c]
    for i in b["it"]:
        t.append([f"{b['mun']}/{b['uf']}", cl(b["org"]), dt(b["fe"]), i[0], met(b, i) or "", cl(i[1])[:500], cl(i[2]), i[3], i[4], i[5], b["lp"]])
        fmt(t, [(8, '#,##0.##'), (9, '#,##0.00'), (10, '#,##0.00')])
        if k % 2: [setattr(x, "fill", cz) for x in t[t.max_row]]
t.auto_filter.ref = t.dimensions
wb.save(sys.argv[3])
for n in NM[:5] + NM[8:]:
    for _, i, c in sorted([x for x in L if x[0] == n], key=lambda x: -x[1][3])[:6]:
        b = B[c]; print(n[:10], "|", f"{i[3]:,.0f} {cl(i[2])[:14]} @ {i[4]}", "|", f"{b['mun']}/{b['uf']}", f"R$ {(b['v'] or 0):,.0f}", dt(b["fe"]), b["mod"][:12], "|", cl(i[1])[:70])
