"""Avisos de licitação do foco DigitalGov nos DIÁRIOS OFICIAIS municipais (Querido Diário), para achar o que não está no PNCP.
Busca frases do foco, guarda só trechos que são aviso/edital de licitação (não resultado, homologação, contrato), tenta ler
data da sessão e modalidade, e marca se o município já tem licitação do mesmo tema no PNCP.
Uso: python3 busca_diarios.py saida.json [dias=15] [geral.json do PNCP para cruzar]"""
import json, re, sys, time, unicodedata, urllib.parse, urllib.request
from datetime import date, datetime, timedelta

SAIDA = sys.argv[1]; DIAS = int(sys.argv[2]) if len(sys.argv) > 2 else 15
PNCP = json.load(open(sys.argv[3])) if len(sys.argv) > 3 else []
API = "https://api.queridodiario.org.br/gazettes"
nm = lambda s: " ".join(re.sub(r"[^a-z0-9/ ]", " ", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()).split())  # noqa: E731
TERMOS = [("doc", '"digitalização de documentos"'), ("doc", '"gestão documental"'), ("doc", '"gestão eletrônica de documentos"'), ("doc", '"digitalização do acervo"'),
          ("doc", '"guarda de documentos"'), ("doc", '"organização do arquivo"'), ("ust", '"unidade de serviço técnico"'), ("ust", '"pontos de função"'),
          ("dev", '"fábrica de software"'), ("dev", '"desenvolvimento de software"'), ("dev", '"desenvolvimento de sistemas"'),
          ("sus", '"sustentação de sistemas"'), ("sus", '"manutenção de sistemas"'), ("mensal", '"locação de software"'), ("mensal", '"locação de sistemas"'),
          ("mensal", '"licença de uso de software"'), ("mensal", '"sistema integrado de gestão"'), ("tic", '"service desk"'), ("tic", '"serviços de tecnologia da informação"')]
AVISO = re.compile(r"aviso de (licitacao|abertura|pregao|edital|reabertura)|pregao (eletronico|presencial)|edital (de )?(pregao|licitacao|concorrencia)|concorrencia eletronica|abertura (da sessao|das propostas)|sessao publica|recebimento das propostas|credenciamento|objeto[: ]|contratacao de empresa|registro de precos|licitacao")
FORA = re.compile(r"homologa|adjudica|suspensao|adiamento|sine die|extrato de dispensa|dispensa de licitacao n|scanners? de mesa|capitulo|regulament|lei federal n|justificativa de necessidade|plano anual|pca\b|estudo tecnico preliminar|resultado (do|de) (julgamento|licitacao)|extrato (do |de )?contrato|ratifica|termo aditivo|ata de registro de precos n|vencedor|aviso de (suspensao|cancelamento|revogacao)|revogad|deserta|fracassad|lei n|decreto n")
DATA = re.compile(r"(?:abertura|sessao|propostas? ate|recebimento|realizada|dia|data)[^0-9]{0,60}(\d{1,2})[/.](\d{1,2})[/.](\d{4})")
MOD = re.compile(r"(pregao eletronico|pregao presencial|concorrencia eletronica|concorrencia|dispensa eletronica|credenciamento|tomada de precos)\s*(n[o.]?\s*[\d/.-]+)?")
hoje = date.today(); desde = hoje - timedelta(days=DIAS)


def get(params):
    for t in range(4):
        try:
            req = urllib.request.Request(API + "?" + urllib.parse.urlencode(params), headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) busca-licitacoes", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as f:
                return json.load(f)
        except Exception:  # noqa: BLE001
            time.sleep(2 + 3 * t)
    return None


achados = {}
for cat, termo in TERMOS:
    off = 0
    while off < 600:
        d = get({"querystring": f'({termo}) + ("pregão" | "licitação" | "edital" | "credenciamento")', "published_since": desde.isoformat(), "published_until": hoje.isoformat(), "size": 100, "offset": off,
                 "excerpt_size": 700, "number_of_excerpts": 3, "sort_by": "descending_date"})
        if not d:
            break
        gs = d.get("gazettes") or []
        for g in gs:
            for ex in g.get("excerpts") or []:
                t = " ".join(ex.split()); n = nm(t)
                if not AVISO.search(n) or FORA.search(n) or not re.search(nm(termo.strip('"'))[:18], n):
                    continue
                k = (g.get("territory_id"), g.get("date"), n[:120])
                if k in achados:
                    achados[k]["cats"].add(cat); continue
                ds = [datetime(int(a), int(m), int(dd)) for dd, m, a in DATA.findall(n) if 1 <= int(m) <= 12 and 1 <= int(dd) <= 31]
                futuras = [x for x in ds if x.date() >= hoje]
                mo = MOD.search(n)
                achados[k] = {"mun": g.get("territory_name"), "uf": g.get("state_code"), "ibge": g.get("territory_id"), "publicado": g.get("date"),
                              "url": g.get("url") or g.get("txt_url"), "trecho": t[:700], "cats": {cat}, "termo": termo.strip('"'),
                              "modalidade": (mo.group(0) if mo else ""), "sessao": min(futuras).strftime("%Y-%m-%d") if futuras else "",
                              "sessao_passou": bool(ds) and not futuras}
        off += len(gs)
        if not gs or off >= (d.get("total_gazettes") or 0):
            break
        time.sleep(0.5)
# cruza com o PNCP: município já tem licitação do mesmo tema aberta no PNCP?
pmun = {}
for x in PNCP:
    pmun.setdefault((nm(x["mun"]), x["uf"]), []).append(x)
saida = []
for a in achados.values():
    if a["sessao_passou"]:
        continue  # a data da sessão citada no aviso já passou
    p = pmun.get((nm(a["mun"]), a["uf"]), [])
    a["no_pncp"] = [x["lp"] for x in p][:3]
    a["cats"] = sorted(a["cats"])
    saida.append(a)
saida.sort(key=lambda a: (a["sessao"] or "9999", a["mun"]))
json.dump(saida, open(SAIDA, "w"), ensure_ascii=False, indent=1)
fora = [a for a in saida if not a["no_pncp"]]
print(f"{len(saida)} avisos de licitação do foco em diários oficiais ({DIAS} dias); {len(fora)} sem licitação do município no PNCP; {sum(1 for a in saida if a['sessao'])} com data de sessão futura")
