"""Varredura rápida e barata do foco DigitalGov no PNCP (sem PDF): busca termos do foco, separa o que é novo
em relação aos relatórios anteriores e gera 2 textos de WhatsApp:
  varredura.txt   -> novas (com valor, itens, distância, links) + as que fecham até amanhã
  palavras.txt    -> 1 mensagem COMPLETA por palavra-chave (todas as licitações, itens, datas, plataforma, links)
  mensagens.txt   -> 9 mensagens por tema (digitalização, GED, UST, PF, sprint, desenvolvimento, sustentação, manutenção, TIC)
Uso: python3 varredura_rapida.py PASTA_SAIDA [relatorios_anteriores.txt ...]"""
import csv, glob, json, math, os, re, subprocess, sys, unicodedata, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from categorias_ti import categoria, metricas  # noqa: E402

OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
ANTES = set(re.findall(r"editais/(\d+/\d+/\d+)", "".join(open(f).read() for f in sys.argv[2:] if os.path.exists(f))))
TERMOS = ["digitalizacao", "gestao documental", "gestao eletronica de documentos", "ponto de funcao", "unidade de servico tecnico", "fabrica de software",
          "desenvolvimento de software", "sustentacao de sistemas", "manutencao de sistemas", "locacao de sistema", "locacao de software", "service desk", "sprint"]
RUIDO = re.compile(r"rede privada de dados|netbackup|veritas|backup|link de (dados|internet)|telefonia", re.I)
NOME = {"doc": "Digitalização/GED", "ust": "UST/PF", "dev": "Desenvolvimento", "sus": "Sustentação", "tic": "TI"}
T = datetime.now(timezone.utc) - timedelta(hours=3); AGORA = T.strftime("%Y-%m-%dT%H:%M"); AMANHA = (T + timedelta(days=1)).strftime("%Y-%m-%d")
nm = lambda s: unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()  # noqa: E731


def lk(c):
    s, a = c.split("-")[2].split("/")
    return f"{c.split('-')[0]}/{a}/{int(s)}"


def buscar(t):
    f = os.path.join(OUT, t.replace(" ", "_") + ".ndjson")
    with open(f, "w") as o:
        subprocess.run(["pncp", "search", t, "--status", "recebendo_proposta", "--tipo", "edital", "--all", "--limit", "1500", "--ndjson", "-q"], stdout=o, stderr=subprocess.DEVNULL, timeout=360)
    return f


E = {}; PAL = {}
for termo, f in zip(TERMOS, ThreadPoolExecutor(13).map(buscar, TERMOS)):
    for linha in open(f):
        try:
            e = json.loads(linha)
        except Exception:  # noqa: BLE001
            continue
        if (e.get("data_fim_vigencia") or "")[:16] > AGORA and (k := categoria(e.get("description") or "")) and not RUIDO.search(e.get("description") or ""):
            E[e["numero_controle_pncp"]] = (k, e); PAL.setdefault(termo, []).append(e["numero_controle_pncp"])


def get(u):
    for _ in range(3):
        try:
            with urllib.request.urlopen(u, timeout=40) as f:
                return json.load(f)
        except Exception:  # noqa: BLE001
            pass


def det(c):
    cnpj, a, s = lk(c).split("/"); b = "https://pncp.gov.br/api"
    return c, get(f"{b}/consulta/v1/orgaos/{cnpj}/compras/{a}/{s}") or {}, get(f"{b}/pncp/v1/orgaos/{cnpj}/compras/{a}/{s}/itens?pagina=1&tamanhoPagina=500") or []


D = {c: (d, it) for c, d, it in ThreadPoolExecutor(10).map(det, E)}
GEO = {r[0]: (float(r[2]), float(r[3])) for r in csv.reader(open(os.path.join(AQUI, "..", "painel-estatico", "geo", "municipios.csv"))) if r[0].isdigit()}


def km(ib):
    if str(ib) not in GEO:
        return "?"
    la, lo = GEO[str(ib)]; A = (-18.7334, -43.3638); p = math.pi / 180
    return round(12742 * math.asin(math.sqrt(math.sin((la - A[0]) * p / 2) ** 2 + math.cos(A[0] * p) * math.cos(la * p) * math.sin((lo - A[1]) * p / 2) ** 2)))


def brl(v):
    if not v:
        return "valor não informado"
    return ("R$ " + (f"{v / 1e6:,.2f} mi" if v >= 1e6 else f"{v / 1e3:,.1f} mil")).replace(",", "X").replace(".", ",").replace("X", ".")


X = []
for c, (k, e) in E.items():
    d, it = D[c]; ob = d.get("objetoCompra") or e.get("description") or ""
    X.append(dict(c=c, k=k, e=e, d=d, it=it, ob=ob, v=d.get("valorTotalEstimado") or sum((i.get("valorTotal") or 0) for i in it),
                  m=metricas(ob, " ".join(i.get("descricao") or "" for i in it)) or [], nova=lk(c) not in ANTES))
X.sort(key=lambda x: -x["v"])

# 1. varredura: novas + fecham até amanhã
N = [x for x in X if x["nova"]]
t = [f"*🔎 VARREDURA · {T:%d/%m} às {T:%H:%M} · {len(X)} abertas no foco · {len(N)} novas*", ""]
for n, x in enumerate(N, 1):
    e, d = x["e"], x["d"]; f = e["data_fim_vigencia"]
    t += [f"*{n}. {e['municipio_nome']}/{e['uf']}* · {NOME[x['k']]}" + (f" · 📏 {', '.join(x['m'])}" if x["m"] else ""), f"🏛️ {e['orgao_nome'][:70]}",
          f"💰 *{brl(x['v'])}* · {e.get('modalidade_licitacao_nome')}{' · SRP' if d.get('srp') else ''}",
          f"⏳ *fecha {f[8:10]}/{f[5:7]} {f[11:16]}* · 📍 {km(e.get('codigo_ibge'))} km de Alvorada de Minas", f"📝 {' '.join(x['ob'].split())[:230]}"]
    for i in x["it"][:3]:
        q = i.get("quantidade"); q = int(q) if q and float(q).is_integer() else q
        t.append(f"   • {q} {i.get('unidadeMedida') or ''} — {' '.join((i.get('descricao') or '').split())[:80]} — {brl(i.get('valorTotal'))}")
    t += [f"🔗 https://pncp.gov.br/app/editais/{lk(x['c'])}"] + ([f"🖥️ Disputa: {d['linkSistemaOrigem']}"] if d.get("linkSistemaOrigem") else []) + [""]
F = sorted((x for x in X if x["e"]["data_fim_vigencia"][:10] <= AMANHA), key=lambda x: x["e"]["data_fim_vigencia"])
if F:
    t.append("*⏰ FECHAM ATÉ AMANHÃ*")
    t += [f"• {x['e']['data_fim_vigencia'][8:10]}/{x['e']['data_fim_vigencia'][5:7]} {x['e']['data_fim_vigencia'][11:16]} · {x['e']['municipio_nome']}/{x['e']['uf']} · {brl(x['v'])} · "
          f"{' '.join(x['ob'].split())[:70]} · https://pncp.gov.br/app/editais/{lk(x['c'])}" for x in F]
open(os.path.join(OUT, "varredura.txt"), "w").write("\n".join(t) + "\n")

# 2. mensagens por tema
G = {g: [] for g in ["DIGITALIZAÇÃO", "GED / GESTÃO DOCUMENTAL", "UST", "PF – PONTO DE FUNÇÃO", "SPRINT", "DESENVOLVIMENTO DE SOFTWARE", "SUSTENTAÇÃO", "MANUTENÇÃO DE SISTEMAS", "TIC – SERVIÇOS DE TI"]}
EMO = dict(zip(G, ["📄", "🗂️", "⏱️", "📐", "🏃", "💻", "🛠️", "🔧", "🖥️"]))
for x in X:
    k, o, m = x["k"], nm(x["ob"]), x["m"]
    if k == "doc" and re.search(r"digitaliz|microfilm|escane", o): G["DIGITALIZAÇÃO"].append(x)
    if k == "doc" and re.search(r"\bged\b|gestao (eletronica de documentos|documental)|gerenciamento eletronico|arquiv|document", o): G["GED / GESTÃO DOCUMENTAL"].append(x)
    if "UST" in m: G["UST"].append(x)
    if "PF" in m: G["PF – PONTO DE FUNÇÃO"].append(x)
    if "Sprint" in m: G["SPRINT"].append(x)
    if k in ("dev", "ust") and re.search(r"desenvolv|fabrica de software|sistema", o): G["DESENVOLVIMENTO DE SOFTWARE"].append(x)
    if k == "sus": G["SUSTENTAÇÃO"].append(x)
    if k in ("sus", "dev", "ust", "tic") and re.search(r"manutenc", o): G["MANUTENÇÃO DE SISTEMAS"].append(x)
    if k == "tic": G["TIC – SERVIÇOS DE TI"].append(x)
out = []
for n, (g, L) in enumerate(G.items(), 1):
    t = [f"===== MENSAGEM {n} — {g} =====", "", f"{EMO[g]} *{g}* · licitações abertas · {T:%d/%m/%Y}", f"_{len(L)} oportunidade(s) · DigitalGov_", ""]
    if not L:
        t.append("Nenhuma licitação aberta hoje com esse tema/métrica no PNCP (NÃO LOCALIZADO).")
    for i, x in enumerate(L[:15], 1):
        e, d = x["e"], x["d"]; f = e["data_fim_vigencia"]
        t += [f"*{i}. {e['municipio_nome']}/{e['uf']}* — *{brl(x['v'])}*" + (" 🆕" if x["nova"] else ""), f"🏛️ {e['orgao_nome'][:60].title()}", f"📝 {' '.join(x['ob'].split())[:150]}",
              f"⏳ Fecha *{f[8:10]}/{f[5:7]} às {f[11:16]}* · 📍 {km(e.get('codigo_ibge'))} km de Alvorada de Minas" + (f" · 📏 {', '.join(x['m'])}" if x["m"] else ""),
              f"🔗 https://pncp.gov.br/app/editais/{lk(x['c'])}"] + ([f"🖥️ Disputa: {d['linkSistemaOrigem']}"] if d.get("linkSistemaOrigem") else []) + [""]
    if len(L) > 15:
        t.append(f"_… e mais {len(L) - 15} (peça a lista completa)._")
    out.append("\n".join(t))
open(os.path.join(OUT, "mensagens.txt"), "w").write("\n\n".join(out) + "\n")
# 3. uma mensagem COMPLETA por palavra-chave
ROT = {"digitalizacao": "DIGITALIZAÇÃO", "gestao documental": "GESTÃO DOCUMENTAL", "gestao eletronica de documentos": "GED – GESTÃO ELETRÔNICA DE DOCUMENTOS",
       "ponto de funcao": "PONTO DE FUNÇÃO (PF)", "unidade de servico tecnico": "UST – UNIDADE DE SERVIÇO TÉCNICO", "fabrica de software": "FÁBRICA DE SOFTWARE",
       "desenvolvimento de software": "DESENVOLVIMENTO DE SOFTWARE", "sustentacao de sistemas": "SUSTENTAÇÃO DE SISTEMAS", "manutencao de sistemas": "MANUTENÇÃO DE SISTEMAS",
       "locacao de sistema": "LOCAÇÃO DE SISTEMA", "locacao de software": "LOCAÇÃO DE SOFTWARE", "service desk": "SERVICE DESK", "sprint": "SPRINT"}
PX = {x["c"]: x for x in X}
dt = lambda s: f"{s[8:10]}/{s[5:7]}/{s[:4]} {s[11:16]}" if s else "NÃO INFORMADO"  # noqa: E731
out = []
for n, termo in enumerate(TERMOS, 1):
    L = sorted({c: PX[c] for c in PAL.get(termo, []) if c in PX}.values(), key=lambda x: x["e"]["data_fim_vigencia"])
    soma = sum(x["v"] for x in L); perto = min(L, key=lambda x: km(x["e"].get("codigo_ibge")) if isinstance(km(x["e"].get("codigo_ibge")), int) else 9e9) if L else None
    t = [f"===== MENSAGEM {n} — PALAVRA-CHAVE: {ROT[termo]} =====", "", f"🔑 *{ROT[termo]}*", f"📅 Licitações com proposta aberta · {T:%d/%m/%Y} · PNCP", ""]
    if not L:
        out.append("\n".join(t + ["Nenhuma licitação aberta hoje com essa palavra-chave no foco (NÃO LOCALIZADO)."])); continue
    t += [f"📊 *{len(L)} licitação(ões)* · soma estimada *{brl(soma)}* · {sum(1 for x in L if x['nova'])} 🆕 novas",
          f"⏰ Fecha primeiro: {L[0]['e']['municipio_nome']}/{L[0]['e']['uf']} em {dt(L[0]['e']['data_fim_vigencia'])}",
          f"📍 Mais perto: {perto['e']['municipio_nome']}/{perto['e']['uf']} ({km(perto['e'].get('codigo_ibge'))} km de Alvorada de Minas)", "", "━━━━━━━━━━━━━━━", ""]
    for i, x in enumerate(L, 1):
        e, d = x["e"], x["d"]
        num = f"{d.get('numeroCompra') or ''}/{d.get('anoCompra') or ''}".strip("/")
        t += [f"*{i}. {e['municipio_nome']}/{e['uf']}*" + (" 🆕" if x["nova"] else "") + f" · {NOME[x['k']]}",
              f"🏛️ *Órgão:* {e['orgao_nome'].title()}" + (f" — {(d.get('unidadeOrgao') or {}).get('nomeUnidade', '').title()}" if (d.get('unidadeOrgao') or {}).get('nomeUnidade') and nm((d.get('unidadeOrgao') or {}).get('nomeUnidade')) != nm(e['orgao_nome']) else ""),
              f"📌 *Modalidade:* {d.get('modalidadeNome') or e.get('modalidade_licitacao_nome')}" + (f" nº {num}" if num else "") + (f" · {d['modoDisputaNome']}" if d.get("modoDisputaNome") else "") + (" · Registro de Preços" if d.get("srp") else "") + (f" · Processo {d['processo']}" if d.get("processo") else ""),
              f"💰 *Valor estimado:* {brl(x['v'])}" + (f" · 📏 Métrica: {', '.join(x['m'])}" if x["m"] else ""),
              f"🟢 *Abre:* {dt((d.get('dataAberturaProposta') or e.get('data_inicio_vigencia') or '')[:16])}",
              f"🔴 *Fecha:* {dt(e['data_fim_vigencia'][:16])}",
              f"📍 *Distância:* {km(e.get('codigo_ibge'))} km de Alvorada de Minas/MG",
              f"🖥️ *Plataforma:* {d.get('usuarioNome') or 'NÃO LOCALIZADO'}",
              f"📝 *Objeto:* {' '.join(x['ob'].split())[:500]}"]
        if x["it"]:
            t.append(f"📦 *Itens ({len(x['it'])}):*")
            for ni, it in enumerate(x["it"][:8], 1):
                q = it.get("quantidade"); q = int(q) if q and float(q).is_integer() else q
                vu = it.get("valorUnitarioEstimado")
                t.append(f"   {ni}. {q} {it.get('unidadeMedida') or ''} — {' '.join((it.get('descricao') or '').split())[:110]}" + (f" — unit. {brl(vu)}" if vu else "") + f" — total {brl(it.get('valorTotal'))}")
            if len(x["it"]) > 8:
                t.append(f"   … e mais {len(x['it']) - 8} itens no edital")
        t += [f"🔗 *Edital (PNCP):* https://pncp.gov.br/app/editais/{lk(x['c'])}"] + ([f"🔗 *Disputa:* {d['linkSistemaOrigem']}"] if d.get("linkSistemaOrigem") else []) + ["", "━━━━━━━━━━━━━━━", ""]
    t.append("_DigitalGov · dados oficiais do PNCP · confira sempre o edital_")
    out.append("\n".join(t))
# 4. dados estruturados para o app (seção "Mensagens por palavra-chave")
REG = {}
for x in X:
    e, d = x["e"], x["d"]; u = d.get("unidadeOrgao") or {}
    REG[x["c"]] = dict(lp=f"https://pncp.gov.br/app/editais/{lk(x['c'])}", ld=d.get("linkSistemaOrigem") or "", mun=e["municipio_nome"], uf=e["uf"], org=e["orgao_nome"],
                       un=u.get("nomeUnidade") or "", mod=d.get("modalidadeNome") or e.get("modalidade_licitacao_nome") or "", num=f"{d.get('numeroCompra') or ''}/{d.get('anoCompra') or ''}".strip("/"),
                       disp=d.get("modoDisputaNome") or "", srp=bool(d.get("srp")), proc=d.get("processo") or "", v=x["v"] or 0, m=x["m"], cat=NOME[x["k"]],
                       ab=(d.get("dataAberturaProposta") or e.get("data_inicio_vigencia") or "")[:16], fe=e["data_fim_vigencia"][:16], km=km(e.get("codigo_ibge")),
                       plat=d.get("usuarioNome") or "", obj=" ".join(x["ob"].split()), nova=x["nova"],
                       it=[[i.get("quantidade"), i.get("unidadeMedida") or "", " ".join((i.get("descricao") or "").split())[:160], i.get("valorUnitarioEstimado"), i.get("valorTotal")] for i in x["it"][:12]], nit=len(x["it"]))
json.dump({"gerado": T.strftime("%Y-%m-%dT%H:%M"), "reg": REG, "palavras": [[ROT[k], sorted(set(PAL.get(k, [])) & set(REG), key=lambda c: REG[c]["fe"])] for k in TERMOS],
           "temas": [[g, [x["c"] for x in L]] for g, L in G.items()]}, open(os.path.join(OUT, "mensagens.json"), "w"), ensure_ascii=False)
open(os.path.join(OUT, "palavras.txt"), "w").write("\n\n".join(out) + "\n")

print(f"{len(X)} abertas no foco · {len(N)} novas · {len(F)} fecham até amanhã")
for x in N:
    print(f"  NOVA {x['e']['municipio_nome']}/{x['e']['uf']} {brl(x['v'])} fecha {x['e']['data_fim_vigencia'][:16]} {NOME[x['k']]} {x['m']} | {' '.join(x['ob'].split())[:90]}")
print(" | ".join(f"{g}: {len(L)}" for g, L in G.items()))
print("palavras:", " | ".join(f"{ROT[k]}: {len(set(v) & set(PX))}" for k, v in PAL.items()))
