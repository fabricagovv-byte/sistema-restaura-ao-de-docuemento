"""Todas as licitações abertas de digitalização (serviço) achadas: título ou itens. Uso: python3 digitalizacao.py tabelas_itens.json c1.json,c2.json,c3.json SAIDA.xlsx DATA_MIN"""
import json, re, sys, unicodedata, math
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE as ILL
nm = lambda s: unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
cl = lambda s: ILL.sub(" ", " ".join((s or "").split()))
HOJE = sys.argv[4]; B = {}
T = json.load(open(sys.argv[1]))
for c, r in T["reg"].items():
    B[c] = dict(mun=r["mun"], uf=r["uf"], org=r["org"], mod=r.get("mod") or "", v=r["v"] or 0, fe=r["fe"], obj=r["obj"], lp=r["lp"], ld=r.get("ld") or "", km=r.get("km"),
                it=[[i.get("numeroItem"), i.get("descricao"), i.get("unidadeMedida"), i.get("quantidade"), i.get("valorUnitarioEstimado"), i.get("valorTotal")] for i in T["itens"].get(c) or []])
for f in sys.argv[2].split(","):
    D = json.load(open(f))
    for c, r in D["reg"].items():
        if c in B: continue
        m = re.match(r"(\d{14})-\d-0*(\d+)/(\d{4})", c)
        B[c] = dict(mun=r[2], uf=r[3], org=r[1], mod=r[4], v=r[5] or 0, fe=r[7], obj=r[8], lp=f"https://pncp.gov.br/app/editais/{m[1]}/{m[3]}/{int(m[2])}" if m else "", ld="", km=None, it=D["itens"].get(c) or [])
geo = {}
import csv
for g in csv.reader(open(sys.argv[5])):
    try: geo[(nm(g[1]), g[5])] = (float(g[2]), float(g[3]))
    except Exception: pass
UF = {"11":"RO","12":"AC","13":"AM","14":"RR","15":"PA","16":"AP","17":"TO","21":"MA","22":"PI","23":"CE","24":"RN","25":"PB","26":"PE","27":"AL","28":"SE","29":"BA","31":"MG","32":"ES","33":"RJ","35":"SP","41":"PR","42":"SC","43":"RS","50":"MS","51":"MT","52":"GO","53":"DF"}
geo = {(k[0], UF.get(k[1], k[1])): v for k, v in geo.items()}
def km(b):
    p = geo.get((nm(b["mun"]), b["uf"]))
    if not p: return None
    la1, lo1, la2, lo2 = map(math.radians, (-18.7334, -43.3638, p[0], p[1]))
    return round(6371 * 2 * math.asin(math.sqrt(math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2)))
DIG = r"digitaliza(cao|r|dos?)|microfilm|indexacao de documento|captura de (imagens|documentos)|conversao (de acervo|para (o )?meio digital)|escaneamento|tratamento (tecnico )?de (acervo|documento)"
EQ = r"impressora|multifuncional|scanner|digitalizador|mesa digitaliz|notebook|computador|monitor|tablet|leitor|camera|outsourcing|copia|franquia|monocrom|colorid|ampliador|teclado|aparelho|raio.?x|odontolog|noticias|escaneamento superior|intraoral"
NAO = r"aquisic.{0,60}(equipament|scanner|impressora|material)|outsourcing de impress|locacao de (impressora|equipamento|multifunciona)|radiolog|raio.?x|odontolog|tomograf|mamograf|ressonancia|digitalizacao de imagens (medicas|radiologicas)|\bcr\b|\bdr\b|telemedicina|tv digital|sinal digital|televis|captura de imagens|camera|video ?monitor|adobe|autodesk|clipping|noticia|impressao|fiscalizacao eletronica|locacao de sistema de gestao publica|plataforma web.{0,80}camara|diagnostico por imagem"
out = []
for c, b in B.items():
    if (b["fe"] or "") < HOJE: continue
    o = nm(b["obj"])
    its = [i for i in b["it"] if re.search(DIG, nm(i[1]) + " " + nm(i[2])) and not re.search(EQ, nm(i[1]))]
    if not (re.search(DIG, o) or its): continue
    if re.search(NAO, o): continue
    v = b["v"] or sum(i[5] or 0 for i in b["it"])
    tags = []
    if re.search(r"microfilm", o + " ".join(nm(i[1]) for i in its)): tags.append("Microfilme")
    if re.search(r"\bged\b|gestao eletronica de documento|gerenciamento eletronico de documento", o + " ".join(nm(i[1]) for i in b["it"])): tags.append("GED")
    if re.search(r"gestao documental|gestao de documentos|arquivistic|organizacao (do|de) (acervo|arquivo)|guarda", o): tags.append("Gestão documental")
    q = sum(i[3] or 0 for i in its if re.search(r"pagina|imagem|folha|face|unidade|documento|digitaliza|servico|\bun\b|und", nm(i[2]) + " " + nm(i[1])) and not re.search(r"milheiro", nm(i[2])))
    mil = sum((i[3] or 0) * 1000 for i in its if re.search(r"milheiro", nm(i[2])))
    out.append(dict(c=c, b=b, v=v, its=its, tags=tags, esc=not re.search(DIG, o), q=q + mil, km=b.get("km") or km(b)))
seen = set(); res = []
for x in sorted(out, key=lambda x: -x["v"]):
    b = x["b"]; k = (b["mun"], b["uf"], round(x["v"])) if x["v"] else (b["mun"], b["uf"], nm(b["obj"])[:60])
    if k in seen: continue
    seen.add(k); res.append(x)
dt = lambda s: f"{s[8:10]}/{s[5:7]}/{s[:4]}" if s else ""
wb = Workbook(); azul = PatternFill("solid", fgColor="1F5F8B"); cz = PatternFill("solid", fgColor="EEF2F6"); br = Font(bold=True, color="FFFFFF")
def cab(ws, H, W):
    ws.append(H)
    for x in ws[ws.max_row]: x.font = br; x.fill = azul; x.alignment = Alignment(wrap_text=True, vertical="center")
    for k, w in enumerate(W, 1): ws.column_dimensions[get_column_letter(k)].width = w
    ws.freeze_panes = "A2"
a = wb.active; a.title = "Digitalização abertas"
cab(a, ["Município/UF", "Órgão", "Modalidade", "Valor estimado (R$)", "Fecha", "Distância de Alvorada (km)", "Também tem", "Escondida? (só nos itens)", "Qtd. digitalização (páginas/imagens/docs)", "Itens de digitalização (qtd · unidade · R$/un)", "Objeto", "Edital (PNCP)", "Disputa"],
    [22, 32, 16, 16, 11, 11, 18, 11, 16, 70, 60, 46, 40])
for k, x in enumerate(res):
    b = x["b"]
    a.append([f"{b['mun']}/{b['uf']}", cl(b["org"]), b["mod"], x["v"] or None, dt(b["fe"]), x["km"], ", ".join(x["tags"]), "SIM" if x["esc"] else "", x["q"] or None,
              "\n".join(f"{i[0]}) {i[3]:,.0f} {cl(i[2])} — {cl(i[1])[:150]}" + (f" — R$ {i[4]:,.2f}/un" if i[4] else " — sigiloso") for i in x["its"][:8]), cl(b["obj"])[:600], b["lp"], b["ld"]])
    for col, f in ((4, '#,##0.00'), (9, '#,##0')): a.cell(a.max_row, col).number_format = f
    for col in (10, 11): a.cell(a.max_row, col).alignment = Alignment(wrap_text=True, vertical="top")
    if k % 2: [setattr(z, "fill", cz) for z in a[a.max_row]]
a.auto_filter.ref = a.dimensions
t = wb.create_sheet("Tabela de itens")
cab(t, ["Município/UF", "Órgão", "Fecha", "Item", "Descrição", "Unidade", "Quantidade", "Valor unitário (R$)", "Valor total (R$)", "Edital (PNCP)"], [22, 32, 11, 6, 80, 14, 13, 15, 16, 46])
for k, x in enumerate(res):
    b = x["b"]
    for i in b["it"] or [[None, "(sem itens publicados)", None, None, None, None]]:
        t.append([f"{b['mun']}/{b['uf']}", cl(b["org"]), dt(b["fe"]), i[0], cl(i[1])[:500], cl(i[2]), i[3], i[4], i[5], b["lp"]])
        for col, f in ((7, '#,##0.##'), (8, '#,##0.00'), (9, '#,##0.00')): t.cell(t.max_row, col).number_format = f
        if k % 2: [setattr(z, "fill", cz) for z in t[t.max_row]]
t.auto_filter.ref = t.dimensions
wb.save(sys.argv[3])
print(len(res), "licitações de digitalização abertas;", sum(1 for x in res if x["esc"]), "escondidas; soma R$", f"{sum(x['v'] for x in res):,.0f}")
for x in res:
    b = x["b"]; i = max(x["its"], key=lambda i: i[3] or 0) if x["its"] else None
    print(f"{b['mun']}/{b['uf']} | R$ {x['v']:,.0f} | {dt(b['fe'])} | {x['km']} km | {','.join(x['tags'])}{' ESC' if x['esc'] else ''} | q={x['q']:,.0f} | {(f'{i[3]:,.0f} {cl(i[2])} @{i[4]}' if i else '')} | {cl(b['obj'])[:70]}")
