"""Mensagens de WhatsApp por palavra-chave (mesma regra da seção 'Por palavra-chave' do app):
cada licitação vira uma mensagem numerada e separada, com o nome da palavra e do grupo (premiada, vai abrir, prevista).
Uso: python3 msg_kw.py todas.json brasil.json saida_dir [palavra1 palavra2 ...]"""
import json, os, re, sys, unicodedata, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

todas, brasil, saida = sys.argv[1:4]
PAL = sys.argv[4:] or ["UST", "ponto de função", "fábrica de software", "sustentação", "locação de sistema", "SaaS", "service desk",
                       "digitalização", "gestão documental", "consultoria", "brita", "areia"]
agora = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=3); AG = agora.strftime("%Y-%m-%dT%H:%M"); HJ = AG[:10]
sem = lambda s: unicodedata.normalize("NFD", s or "").encode("ascii", "ignore").decode().lower()  # noqa: E731
R = json.load(open(todas))["registros"]
B = json.load(open(brasil)); TEMAS = B.get("temas", {}); PREV = B.get("previstas", [])
BUSCA = [sem(f"{r[8]} {r[1]} {r[2]} {r[0]}") for r in R]
TEMA_KW = [(r"^(ust|unidades? de servicos? tecnicos?)$", "ust", r"UST"), (r"^(ponto de funcao|pontos de funcao|pf)$", "ust", r"PF"),
           (r"^(fabrica de software|horas tecnicas)$", "ust", r"UST|PF|horas"),
           (r"^(digitalizacao|gestao documental|ged|indexacao|gestao arquivistica|tratamento documental|escaneamento|microfilmagem)$", "documental", None),
           (r"^(consultoria|assessoria|governanca|pdti)$", "consultoria", None)]


def casa(w):
    s = sem(w).strip()
    if len(s) <= 4:
        rx = re.compile(r"(^|[^a-z0-9])" + re.escape(s) + r"([^a-z0-9]|$)")
        return rx.search
    return lambda t: s in t


def tema_de(c):
    for t in TEMAS.values():
        if c in t["itens"]:
            return t["itens"][c]
    return None


def link(c):
    m = re.match(r"(\d{14})-\d-0*(\d+)/(\d{4})", c)
    return f"https://pncp.gov.br/app/editais/{m.group(1)}/{m.group(3)}/{m.group(2)}"


vv = lambda r: r[5] if r[5] and 0 < r[5] < 2e9 else 0  # noqa: E731
QUADROS = []
for w in PAL:
    ok_t, sw = casa(w), sem(w).strip()
    extra = set()
    for rx, tm, vol in TEMA_KW:
        if re.search(rx, sw) and tm in TEMAS:
            extra |= {c for c, x in TEMAS[tm]["itens"].items() if not vol or re.search(vol, x[1] or "")}
    prem, avir = [], []
    for i, r in enumerate(R):
        if not r[7] or r[7] <= AG or r[7][:4] > str(agora.year + 2):
            continue
        if not (ok_t(BUSCA[i]) or r[0] in extra):
            continue
        (avir if r[12] and r[12] > AG else prem).append(r)
    prem.sort(key=lambda r: (-(tema_de(r[0]) or [0])[0], -vv(r)))
    avir.sort(key=lambda r: (r[12], -vv(r)))
    prev = [x for x in PREV if (not x.get("data") or f"{x['data'][6:10]}-{x['data'][3:5]}-{x['data'][:2]}" >= HJ) and ok_t(sem(f"{x['nome']} {x['orgao']} {x.get('unidade', '')}"))]
    QUADROS.append((w, prem, avir, prev))

# objeto completo, portal da disputa e registro de preços direto da API do PNCP (com cache)
os.makedirs(saida, exist_ok=True)
CF = os.path.join(saida, "api.json")
try:
    API = json.load(open(CF))
except (OSError, ValueError):
    API = {}
for f in ("d27/por-categoria.api.json", "d27/mensagens.api.json"):
    try:
        for k, v in json.load(open(f)).items():
            if v and k not in API:
                API[k] = v
    except (OSError, ValueError):
        pass
alvos = list(dict.fromkeys(re.match(r"(\d{14})-\d-0*(\d+)/(\d{4})", r[0]).group(1, 3, 2) for _, p, a, _ in QUADROS for r in p + a))


def busca(x):
    k = "/".join(x)
    try:
        return k, json.load(urllib.request.urlopen(f"https://pncp.gov.br/api/consulta/v1/orgaos/{x[0]}/compras/{x[1]}/{x[2]}", timeout=40))
    except Exception:
        return k, {}


for _ in range(2):
    falta = [x for x in alvos if not API.get("/".join(x))]
    if not falta:
        break
    with ThreadPoolExecutor(8) as ex:
        for k, d in ex.map(busca, falta):
            if d:
                API[k] = d
json.dump(API, open(CF, "w"), ensure_ascii=False)

SEMANA = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
ESF = {"M": "Municipal", "E": "Estadual", "F": "Federal", "D": "Distrital"}
tit = lambda s: " ".join(p if p in ("de", "da", "do", "dos", "das", "e") else p.capitalize() for p in (s or "").lower().split())  # noqa: E731


def mi(v):
    if not v:
        return "não divulgado"
    if v >= 2e9:
        return "a conferir no edital"
    return f"R$ {v/1e6:.2f} mi".replace(".", ",") if v >= 1e6 else f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def quando(s):
    f = datetime.strptime(s[:16], "%Y-%m-%dT%H:%M"); d = (f.date() - agora.date()).days
    falta = "HOJE" if d == 0 else "amanhã" if d == 1 else f"faltam {d} dias"
    return f, d, f"{SEMANA[f.weekday()]}, {f:%d/%m/%Y} às {f:%H:%M} ({falta})"


LINHA = "━━━━━━━━━━━━━━━━"
SEP = "\n\n════════════════════\n\n"
resumo = []
for qi, (w, prem, avir, prev) in enumerate(QUADROS, 1):
    total = len(prem) + len(avir) + len(prev)
    msgs, n = [], 0
    for grupo, lista in (("prem", prem), ("avir", avir)):
        for r in lista:
            n += 1
            c, org, mun, uf, mod, v, sig, fim, obj, portal, ass, esf, ini = r
            m = re.match(r"(\d{14})-\d-0*(\d+)/(\d{4})", c); d = API.get(f"{m.group(1)}/{m.group(3)}/{m.group(2)}") or {}
            obj = " ".join((d.get("objetoCompra") or obj).split())
            if not d.get("objetoCompra") and len(obj) >= 165:
                obj += "… (resumo; texto completo no edital)"
            tm = tema_de(c)
            if grupo == "prem":
                f, dias, txt = quando(fim)
                cab = f"*🏆 PREMIADA · aberta agora*" + (f" · ⭐ nota {tm[0]}/100" if tm else "")
                prazo = f"📅 *Propostas até {txt}*{' ⚠️' if dias <= 2 else ''}"
            else:
                f, dias, txt = quando(ini)
                cab = "*🔜 VAI ABRIR · propostas ainda não começaram*"
                prazo = f"🔓 *Abre {txt}*\n📅 Propostas até {quando(fim)[2]}"
            L = [f"*📨 MENSAGEM {n}/{total} · 🔑 {w.upper()}*", cab, LINHA, f"🏛️ *{tit(org)}*", f"📍 {mun}/{uf}" + (f" · {ESF[esf]}" if esf in ESF else ""), "",
                 f"📝 *Objeto:* {obj[:700]}", "", f"💰 *Valor estimado:* {'sigiloso' if sig else mi(v)}"]
            if tm and tm[1]:
                L.append(f"📦 *Volume lido no edital:* {tm[1]}")
            L += [f"⚖️ {mod}" + (" · Registro de preços" if d.get("srp") else ""), f"🖥️ Portal: {portal or 'NÃO LOCALIZADO'}", prazo, "",
                  f"🔗 Edital no PNCP: {link(c)}"]
            lo = (tm[2] if tm else "") or d.get("linkSistemaOrigem")
            if lo:
                L.append(f"🌐 Disputa: {lo}")
            L.append(f"Nº PNCP {c}")
            msgs.append("\n".join(L))
    for x in prev:
        n += 1
        msgs.append("\n".join([f"*📨 MENSAGEM {n}/{total} · 🔑 {w.upper()}*", "*📋 PREVISTA · no plano de compras, ainda sem edital*", LINHA,
                               f"🏛️ *{tit(x['orgao'])}*", f"🏢 {x.get('unidade') or ''}".rstrip(), "", f"📝 *Descrição:* {' '.join(x['nome'].split())[:600]}", "",
                               f"💰 *Valor previsto:* {mi(x.get('valor'))}", f"🗓️ *Previsto para:* {x.get('data') or 'NÃO INFORMADO'} (PCA {x.get('ano')})", "",
                               f"🔗 Plano de compras (PNCP): {x['pca']}"]))
    capa = (f"*🔑 {w.upper()} · {agora:%d/%m/%Y}*\n{LINHA}\n🏆 *{len(prem)} premiadas* (abertas agora, melhor nota e maior valor primeiro)\n"
            f"🔜 *{len(avir)} vão abrir* (edital publicado, propostas ainda não começaram)\n📋 *{len(prev)} previstas* no plano de compras\n\n"
            f"Fonte: PNCP, lista de hoje. Uma mensagem por licitação, separadas por ════. ⚠️ = encerra em até 2 dias.")
    nome = re.sub(r"[^a-z0-9]+", "-", sem(w)).strip("-")
    open(os.path.join(saida, f"{qi:02d}-{nome}.txt"), "w").write(capa + SEP + SEP.join(msgs))
    resumo.append(f"{qi:02d}-{nome}.txt: {len(prem)} premiadas · {len(avir)} vão abrir · {len(prev)} previstas")
print("\n".join(resumo))
print(sum(1 for x in alvos if not API.get("/".join(x))), "sem resposta do PNCP (objeto resumido)")
