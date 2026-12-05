import json, re, sys, unicodedata, math
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
nm = lambda s: unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE as ILL
R, I = {}, {}
for f in sys.argv[1].split(","):
    D = json.load(open(f)); R.update(D["reg"]); I.update(D["itens"])
for c in I: I[c] = [[ILL.sub(" ", x) if isinstance(x, str) else x for x in i] for i in I[c]]
for c in R: R[c] = [ILL.sub(" ", x) if isinstance(x, str) else x for x in R[c]]
EQ = r"impressora|multifuncional|scanner|digitalizador|mesa digitaliz|notebook|computador|monitor|tablet|leitor|camera|projetor|nobreak"
RUI = r"ar condicionado|climatiz|refrigera|veicul|automotiv|estacao de tratamento|\bete\b|eletric|predial|elevador|gerador|bomba|hidraul|odontolog|hospitalar|teleprompter|cinegraf|audio|mesa digitalizadora"
SIN = [("UST", r"\bust\b|unidades? de servicos? tecnicos?"), ("Ponto de função", r"pontos? de funcao|\bpf\b"), ("Sprint", r"\bsprints?\b"),
       ("Digitalização/GED", r"digitaliz|microfilm|\bged\b|gestao eletronica de documento|gerenciamento eletronico de documento"),
       ("Gestão documental", r"gestao documental|gestao de documentos|arquivistic|organizacao (do|de) (acervo|arquivo)|tratamento (documental|de acervo)|tabela de temporalidade|plano de classificacao"),
       ("Desenvolvimento", r"desenvolvimento (de|do|dos) (software|sistemas?|aplicativ|portal|solucao|plataforma)|fabrica de software|customizac|programac[a-z]* de (software|sistema)"),
       ("Sustentação/manutenção", r"sustentacao (de|do|dos) (software|sistemas?|solucao|aplica)|manutencao (de|do|dos) software|manutencao (corretiva|evolutiva|adaptativa)[^.;]{0,40}(software|sistemas? (de informac|informatizad|de gestao|web|legado))"),
       ("Horas técnicas TI", r"horas?.{0,40}(analista|desenvolvedor|programador|tecnologia|sistemas?|software|\bti\b|banco de dados|consultor de ti)|(analista|desenvolvedor|programador|cientista de dados|arquiteto de (software|solucoes)).{0,60}hora"),
       ("Software/sistema", r"software|sistemas? (de gestao|informatizad|integrad|web)|licen[cs]a.{0,20}(uso|software|sistema)|locacao de (software|sistema)|aplicativ|plataforma (digital|web|tecnologic|online)|tecnologia da informacao|\btic\b|banco de dados|business intelligence|\bbi\b|inteligencia artificial|computacao em nuvem|cloud")]
PESO = {"UST": 30, "Ponto de função": 30, "Sprint": 30, "Digitalização/GED": 25, "Gestão documental": 22, "Desenvolvimento": 22, "Sustentação/manutenção": 20, "Horas técnicas TI": 18, "Software/sistema": 8}
out = []; vistos = set()
for c, r in R.items():
    o = nm(r[8]); its = I.get(c) or []
    achou = {}
    for n, rx in SIN:
        hits = [i for i in its if re.search(rx, nm(i[1]) + " " + nm(i[2])) and not re.search(EQ, nm(i[1]))]
        if hits or re.search(rx, o): achou[n] = hits
    if not achou: continue
    if re.search(RUI, o) and not re.search(r"software|tecnologia da informacao|desenvolvimento de sistema|digitalizacao de documento|\bust\b", o): continue
    if re.search(r"^(registro de precos? (para|visando) (a )?(futura e eventual )?)?aquisic|fornecimento de (equipamentos|materia)", o) and not set(achou) & {"UST", "Ponto de função", "Sprint"}: continue
    k = (r[2], r[3], round(r[5] or 0)) if (r[5] or 0) > 0 else (r[2], r[3], o[:60])
    if k in vistos: continue
    vistos.add(k)
    if set(achou) == {"UST"} and re.search(r"engenharia|projeto (eletrico|arquitet|estrutural)", o): continue
    escondido = not re.search("|".join(rx for _, rx in SIN[:8]), o)  # sinal forte só nos itens
    v = r[5] or sum((i[5] or 0) for i in its)
    nota = sum(PESO[n] for n in achou) + (min(30, 7 * math.log10(max(v, 1e4) / 1e4)) if v else 0) + (10 if escondido and set(achou) - {"Software/sistema"} else 0)
    if set(achou) == {"Software/sistema"} and not any(achou.values()): nota -= 10
    out.append([round(nota), c, r, v, achou, escondido, its])
out.sort(key=lambda x: -x[0])
fortes = [x for x in out if set(x[4]) - {"Software/sistema"}]
print(len(out), "com sinal de TI/documento;", len(fortes), "com sinal forte;", sum(1 for x in fortes if x[5]), "escondidas (só nos itens)")
dt = lambda s: f"{s[8:10]}/{s[5:7]}/{s[:4]}" if s else ""
link = lambda c: (lambda m: f"https://pncp.gov.br/app/editais/{m[1]}/{m[3]}/{int(m[2])}")(re.match(r"(\d{14})-\d-0*(\d+)/(\d{4})", c))
wb = Workbook(); azul = PatternFill("solid", fgColor="1F5F8B"); cinza = PatternFill("solid", fgColor="EEF2F6"); br = Font(bold=True, color="FFFFFF")
def cab(ws, H, L):
    ws.append(H)
    for x in ws[ws.max_row]: x.font = br; x.fill = azul; x.alignment = Alignment(wrap_text=True)
    for k, w in enumerate(L, 1): ws.column_dimensions[get_column_letter(k)].width = w
    ws.freeze_panes = "A2"
a = wb.active; a.title = "Escondidas em consultoria"
cab(a, ["Nota", "Escondida? (sinal só nos itens)", "O que tem dentro", "Município/UF", "Órgão", "Modalidade", "Valor (R$)", "Fecha", "Objeto (como publicado)", "Itens que revelam o serviço", "Edital (PNCP)"], [7, 12, 30, 22, 34, 16, 16, 11, 60, 80, 48])
for k, (nota, c, r, v, ach, esc, its) in enumerate(fortes + [x for x in out if x not in fortes]):
    hits = []; [hits.append(i) for h in ach.values() for i in h if i not in hits]
    a.append([nota, "SIM" if esc else "", ", ".join(ach), f"{r[2]}/{r[3]}", r[1], r[4], v or None, dt(r[7]), " ".join(r[8].split())[:600],
              "\n".join(f"{i[0]}) {i[3]} {i[2]} — {i[1][:180]}" + (f" — R$ {i[4]:,.2f}/un" if i[4] else "") for i in hits[:6]), link(c)])
    a.cell(a.max_row, 7).number_format = '#,##0.00'
    for col in (9, 10): a.cell(a.max_row, col).alignment = Alignment(wrap_text=True, vertical="top")
    if k % 2: [setattr(x, "fill", cinza) for x in a[a.max_row]]
a.auto_filter.ref = a.dimensions
b = wb.create_sheet("Tabela de itens")
cab(b, ["Município/UF", "Órgão", "Valor (R$)", "Fecha", "Item", "Descrição", "Unidade", "Quantidade", "Valor unitário (R$)", "Valor total (R$)", "Edital (PNCP)"], [22, 34, 16, 11, 6, 80, 14, 12, 15, 16, 48])
for k, (nota, c, r, v, ach, esc, its) in enumerate(fortes):
    for i in its or [[None, "(sem itens publicados)", None, None, None, None]]:
        b.append([f"{r[2]}/{r[3]}", r[1], v or None, dt(r[7]), i[0], i[1], i[2], i[3], i[4], i[5], link(c)])
        for col, f in ((3, '#,##0.00'), (8, '#,##0.##'), (9, '#,##0.00'), (10, '#,##0.00')): b.cell(b.max_row, col).number_format = f
        if k % 2: [setattr(x, "fill", cinza) for x in b[b.max_row]]
b.auto_filter.ref = b.dimensions
wb.save(sys.argv[2])
json.dump([[n, c, v, list(ach), esc] for n, c, r, v, ach, esc, _ in fortes], open(sys.argv[2] + ".json", "w"), ensure_ascii=False)
for nota, c, r, v, ach, esc, its in fortes[:25]:
    h = next((i for hh in ach.values() for i in hh), None)
    print(nota, "ESC" if esc else "   ", f"{r[2]}/{r[3]}", f"R$ {v:,.0f}", dt(r[7]), "|", ",".join(ach), "|", " ".join(r[8].split())[:90], "||", (f"{h[3]} {h[2]} {h[1][:70]}" if h else ""))
