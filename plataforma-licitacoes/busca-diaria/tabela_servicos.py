import json, re, sys, unicodedata
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
sys.path.insert(0, "/home/user/sistema-restaura-ao-de-docuemento/plataforma-licitacoes/busca-diaria")
from categorias_ti import fixo_mensal
D = json.load(open(sys.argv[1])); R, I = D["reg"], D["itens"]
nm = lambda s: unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
FAM = [("UST", r"\bust\b|unidades? de servicos? tecnicos?"), ("Ponto de função", r"pontos? de funcao|\bpf\b"), ("Sprint", r"\bsprints?\b"), ("Horas", r"\bhoras?\b|\bhst\b|homem.?hora|\bh\b"),
       ("Milheiro (mil páginas)", r"milheiro"), ("Páginas/imagens", r"paginas?|imagens?|folhas?|laudas?|faces?|digitaliza"), ("Metro linear", r"metros? linear|\bml\b|metro"),
       ("Caixas", r"caixas?"), ("Meses (mensal)", r"\bmes\b|\bmeses\b|mensal|\bmensalidade"), ("Licenças/usuários", r"licen|usuario|acesso"), ("Serviço/unidade", r".")]
def fam(it):
    u, d = nm(it.get("unidadeMedida")), nm(it.get("descricao"))
    for n, rx in FAM[:-1]:
        if re.search(rx, u): return n
    for n, rx in FAM[:3]:
        if re.search(rx, d): return n
    return "Serviço/unidade"
def mensal(c):
    try: return bool(fixo_mensal(R[c]["obj"], I[c]))
    except Exception: return False
CAT = [("Digitalização", lambda r, o, c: r["cat"] in ("Digitalização/GED", "Microfilme") and re.search(r"digitaliz|microfilm", o)),
       ("GED", lambda r, o, c: re.search(r"\bged\b|gestao eletronica de documentos|gerenciamento eletronico|processo digital|papel zero", o)),
       ("Gestão documental", lambda r, o, c: re.search(r"gestao documental|gestao de documentos|arquivistic|tratamento documental|organizacao (do|de) (acervo|arquivo)", o)),
       ("UST", lambda r, o, c: "UST" in r["m"] or any(fam(i) == "UST" for i in I[c])),
       ("Ponto de função", lambda r, o, c: "PF" in r["m"] or any(fam(i) == "Ponto de função" for i in I[c])),
       ("Desenvolvimento", lambda r, o, c: r["cat"] in ("Desenvolvimento", "UST/PF") or re.search(r"desenvolvimento de (software|sistemas?)|fabrica de software", o)),
       ("Sustentação", lambda r, o, c: re.search(r"sustentacao", o)),
       ("Manutenção de sistemas", lambda r, o, c: re.search(r"manutenc[a-z]* (corretiva|evolutiva|adaptativa|de (software|sistemas?))|manutencao e suporte|suporte e manutencao", o)),
       ("Fixo mensal de TI", lambda r, o, c: mensal(c))]
dt = lambda s: f"{s[8:10]}/{s[5:7]}/{s[:4]}" if s else ""
wb = Workbook(); azul = PatternFill("solid", fgColor="1F5F8B"); cinza = PatternFill("solid", fgColor="EEF2F6"); branco = Font(bold=True, color="FFFFFF")
def cab(ws, H, larg):
    ws.append(H)
    for c in ws[ws.max_row]: c.font = branco; c.fill = azul; c.alignment = Alignment(wrap_text=True, vertical="center")
    for i, w in enumerate(larg, 1): ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = ws.cell(row=ws.max_row + 1, column=1)
res = wb.active; res.title = "Resumo"
res.append(["Tabela de serviços das licitações abertas do foco DigitalGov — itens oficiais do PNCP"]); res["A1"].font = Font(bold=True, size=13)
res.append(["Cada aba de categoria lista todas as licitações dela, com a tabela de itens completa (quantidade, unidade, valor unitário e total). Aba 'Maiores quantidades' = ranking por tipo de unidade."]); res.append([])
cab(res, ["Categoria", "Licitações", "Itens", "Soma estimada (R$)", "Maior licitação"], [26, 12, 10, 20, 70])
for nome, f in CAT:
    cs = sorted([c for c, r in R.items() if f(r, nm(r["obj"]), c)], key=lambda c: -(R[c]["v"] or 0))
    ws = wb.create_sheet(nome[:31])
    cab(ws, ["Licitação", "Órgão", "Valor da licitação (R$)", "Fecha", "Item", "Descrição do serviço", "Tipo de unidade", "Unidade", "Quantidade", "Valor unitário (R$)", "Valor total do item (R$)", "Edital (PNCP)"],
        [22, 34, 16, 11, 6, 70, 18, 14, 13, 15, 17, 48])
    for k, c in enumerate(cs):
        r = R[c]; its = I[c] or [{}]
        for i in its:
            ws.append([f"{r['mun']}/{r['uf']}", r["org"], r["v"] or None, dt(r["fe"]), i.get("numeroItem"), " ".join((i.get("descricao") or "(sem itens publicados)").split())[:500],
                       fam(i) if i else "", i.get("unidadeMedida"), i.get("quantidade"), i.get("valorUnitarioEstimado"), i.get("valorTotal"), r["lp"]])
            if k % 2: [setattr(x, "fill", cinza) for x in ws[ws.max_row]]
    for row in ws.iter_rows(min_row=2):
        for x, fmtx in ((row[2], '#,##0.00'), (row[8], '#,##0.##'), (row[9], '#,##0.00'), (row[10], '#,##0.00')): x.number_format = fmtx
        row[5].alignment = Alignment(wrap_text=True, vertical="top")
    ws.auto_filter.ref = ws.dimensions
    top = R[cs[0]] if cs else None
    res.append([nome, len(cs), sum(len(I[c]) for c in cs), sum(R[c]["v"] or 0 for c in cs), f"{top['mun']}/{top['uf']} — {top['org']}" if top else "—"])
    res.cell(row=res.max_row, column=4).number_format = '#,##0.00'
mq = wb.create_sheet("Maiores quantidades")
cab(mq, ["Tipo de unidade", "Posição", "Quantidade", "Unidade", "Descrição do serviço", "Valor unitário (R$)", "Valor total do item (R$)", "Licitação", "Órgão", "Fecha", "Edital (PNCP)"], [22, 8, 14, 14, 70, 15, 17, 22, 34, 11, 48])
todos = [(fam(i), i, c) for c, its in I.items() for i in its if i.get("quantidade")]
for n, _ in FAM:
    L = sorted([x for x in todos if x[0] == n], key=lambda x: -(x[1]["quantidade"] or 0))[:15]
    for p, (f_, i, c) in enumerate(L, 1):
        r = R[c]; mq.append([n, p, i["quantidade"], i.get("unidadeMedida"), " ".join((i.get("descricao") or "").split())[:400], i.get("valorUnitarioEstimado"), i.get("valorTotal"), f"{r['mun']}/{r['uf']}", r["org"], dt(r["fe"]), r["lp"]])
        for x, fm in ((mq.cell(mq.max_row, 3), '#,##0.##'), (mq.cell(mq.max_row, 6), '#,##0.00'), (mq.cell(mq.max_row, 7), '#,##0.00')): x.number_format = fm
        mq.cell(mq.max_row, 5).alignment = Alignment(wrap_text=True, vertical="top")
        if n in ("UST", "Ponto de função", "Horas", "Páginas/imagens", "Milheiro (mil páginas)", "Sprint"): [setattr(x, "fill", cinza) for x in mq[mq.max_row]] if p % 2 else None
mq.auto_filter.ref = mq.dimensions
wb.move_sheet("Maiores quantidades", offset=-(len(wb.sheetnames) - 2))
wb.save(sys.argv[2])
for n, _ in FAM[:-1]:
    L = sorted([x for x in todos if x[0] == n], key=lambda x: -(x[1]["quantidade"] or 0))[:4]
    if L: print(n, "|", " ; ".join(f"{x[1]['quantidade']:,.0f} {x[1].get('unidadeMedida')} @ {x[1].get('valorUnitarioEstimado')} — {R[x[2]]['mun']}/{R[x[2]]['uf']} ({' '.join((x[1].get('descricao') or '').split())[:50]})" for x in L))
