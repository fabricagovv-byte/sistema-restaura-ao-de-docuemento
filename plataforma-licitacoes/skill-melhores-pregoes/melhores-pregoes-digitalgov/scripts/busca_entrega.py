#!/usr/bin/env python3
"""Busca e entrega de licitações do PNCP — o mesmo fluxo usado no painel.

    coletar    todas as licitações com proposta aberta no Brasil (27 UFs x modalidades) + itens
    filtrar    palavras-chave, grupos, ⭐ (serviço, sem produto, sem locação), fixo mensal, mudanças
    documentos baixa todos os arquivos do edital de cada licitação escolhida (só o que faltar)
    ficha      ficha completa: dados atualizados do PNCP, todos os itens, arquivos e trechos do edital
    entregar   relatório HTML, planilha CSV, calendário .ics e ZIPs com os documentos por período
    painel     app com três opções: 📅 Hoje, 📌 Amanhã e 🔎 Buscar (nossos interesses, tecnologia ou tudo)
    tudo       coletar -> filtrar -> documentos -> entregar -> painel -> ficha de amanhã

Exemplos:
    python3 busca_entrega.py tudo
    python3 busca_entrega.py coletar --ufs MG,SP
    python3 busca_entrega.py ficha --quando amanha
    python3 busca_entrega.py entregar --quando semana

Fonte única: API pública do PNCP (pncp.gov.br). Nada é inventado: o que falta aparece como
"não informado". Não há login, CAPTCHA nem contorno de bloqueio.
"""
import argparse
import csv
import datetime
import glob
import html
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import regras as R  # noqa: E402

UA = "busca-entrega/1.0"
PNCP = "https://pncp.gov.br"
BRT = datetime.timezone(datetime.timedelta(hours=-3))  # horário de Brasília
UFS = "AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO".split()
# Modalidades com recebimento de propostas (leilões ficam de fora: são venda)
MODALIDADES = {2: "Diálogo competitivo", 3: "Concurso", 4: "Concorrência eletrônica", 5: "Concorrência presencial",
               6: "Pregão eletrônico", 7: "Pregão presencial", 8: "Dispensa", 9: "Inexigibilidade",
               10: "Manifestação de interesse", 11: "Pré-qualificação", 12: "Credenciamento"}
E = html.escape


def agora():
    return datetime.datetime.now(BRT)


def log(*a):
    print(*a, flush=True)


# ============================================================================
# HTTP
# ============================================================================
FALHA = object()  # devolvido por http(..., avisar_falha=True) quando todas as tentativas falham


def http(url, binario=False, tentativas=4, timeout=60, avisar_falha=False):
    """GET com novas tentativas. Devolve JSON (ou bytes), ou None quando não há conteúdo.
    Com avisar_falha=True, devolve FALHA (em vez de None) se o servidor não respondeu, para a coleta refazer."""
    for k in range(tentativas):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*" if binario else "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                dados = r.read()
                if binario:
                    return dados
                return json.loads(dados.decode("utf-8")) if dados.strip() else None
        except urllib.error.HTTPError as e:
            if e.code in (204, 404):
                return None
            time.sleep(2 * (k + 1))
        except Exception:
            time.sleep(2 * (k + 1))
    return FALHA if avisar_falha else None


def ler(p, padrao=None):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return padrao


def gravar(p, obj):
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)
    os.replace(tmp, p)


def slug(t, n=80):
    t = R.norm(t)
    return re.sub(r"[^A-Za-z0-9._-]+", "_", t).strip("_")[:n] or "arquivo"


def pasta_de(x):
    """Nome da pasta dos documentos: 2026-12-15_Iuna-ES_100-2026"""
    return slug(f"{x['fe'][:10]}_{x['mun']}-{x['uf']}_{x['seq']}-{x['ano']}")


def brl(v):
    if v in (None, "", 0):
        return "não informado"
    return ("R$ {:,.2f}".format(float(v))).replace(",", "X").replace(".", ",").replace("X", ".")


def qtd(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return str(v or "")
    s = "{:,.0f}".format(v) if v == int(v) else "{:,.2f}".format(v)
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def dt_br(s):
    if not s:
        return "não informado"
    try:
        return datetime.datetime.fromisoformat(s[:19]).strftime("%d/%m/%Y %H:%M")
    except ValueError:
        return s


# ============================================================================
# 1) COLETAR
# ============================================================================
def _pagina_proposta(uf, mod, pagina, data_final):
    q = urllib.parse.urlencode({"dataFinal": data_final, "codigoModalidadeContratacao": mod, "uf": uf,
                                "pagina": pagina, "tamanhoPagina": 50})
    return http(f"{PNCP}/api/consulta/v1/contratacoes/proposta?{q}", tentativas=6, avisar_falha=True)


def _coleta_uf_mod(par):
    """Todas as páginas de uma UF x modalidade. Página que falha não interrompe: fica marcada para refazer.
    Devolve (uf, mod, registros, total_informado_pelo_pncp, completo?)."""
    uf, mod, data_final = par
    r = _pagina_proposta(uf, mod, 1, data_final)
    if r is FALHA:
        return uf, mod, [], None, False
    if not r or not r.get("data"):
        return uf, mod, [], 0, True
    total = r.get("totalRegistros") or len(r["data"])
    paginas = r.get("totalPaginas") or (1 + (r.get("paginasRestantes") or 0))
    out, completo = list(r["data"]), True
    for p in range(2, min(paginas, 400) + 1):
        rp = _pagina_proposta(uf, mod, p, data_final)
        if rp is FALHA:
            completo = False
        elif rp and rp.get("data"):
            out += rp["data"]
    return uf, mod, out, total, completo


def _normaliza(c):
    org = c.get("orgaoEntidade") or {}
    un = c.get("unidadeOrgao") or {}
    cnpj, ano, seq = org.get("cnpj"), c.get("anoCompra"), c.get("sequencialCompra")
    v = c.get("valorTotalEstimado")
    return {
        "id": c.get("numeroControlePNCP"), "cnpj": cnpj, "ano": ano, "seq": seq,
        "org": org.get("razaoSocial") or "", "unidade": un.get("nomeUnidade") or "",
        "mun": un.get("municipioNome") or "", "uf": un.get("ufSigla") or "",
        "mod": c.get("modalidadeNome") or "", "num": c.get("numeroCompra") or "", "proc": c.get("processo") or "",
        "v": float(v) if v else None, "ab": (c.get("dataAberturaProposta") or "")[:16],
        "fe": (c.get("dataEncerramentoProposta") or "")[:16], "obj": " ".join((c.get("objetoCompra") or "").split()),
        "info": " ".join((c.get("informacaoComplementar") or "").split()), "ld": c.get("linkSistemaOrigem") or "",
        "srp": bool(c.get("srp")), "disputa": c.get("modoDisputaNome") or "", "sit": c.get("situacaoCompraNome") or "",
        "lp": f"{PNCP}/app/editais/{cnpj}/{ano}/{seq}",
    }


def itens_da_compra(x):
    """Todos os itens: [qtd, unidade, descrição, unitário, total, 'M'/'S', sigiloso]."""
    out, p = [], 1
    while p <= 20:
        r = http(f"{PNCP}/api/pncp/v1/orgaos/{x['cnpj']}/compras/{x['ano']}/{x['seq']}/itens?pagina={p}&tamanhoPagina=500")
        if r is None:
            return out if p > 1 else None
        out += [[i.get("quantidade"), (i.get("unidadeMedida") or "").strip(), " ".join((i.get("descricao") or "").split()),
                 i.get("valorUnitarioEstimado"), i.get("valorTotal"), i.get("materialOuServico"), bool(i.get("orcamentoSigiloso"))]
                for i in r]
        if len(r) < 500:
            return out
        p += 1
    return out


def cmd_coletar(a):
    t0 = time.time()
    saida = a.saida or os.path.join(a.dados, agora().strftime("%Y-%m-%d_%H%M"))
    os.makedirs(saida, exist_ok=True)
    ufs = [u.strip().upper() for u in a.ufs.split(",")] if a.ufs else UFS
    data_final = (agora() + datetime.timedelta(days=900)).strftime("%Y%m%d")
    pares = [(uf, m, data_final) for uf in ufs for m in MODALIDADES]
    brutos, por_uf = {}, Counter()

    def junta(resultados):
        """Soma os registros e devolve os pares UF x modalidade que vieram incompletos."""
        refazer = []
        for uf, mod, lista, total, completo in resultados:
            ids = set()
            for c in lista:
                x = _normaliza(c)
                if x["id"]:
                    ids.add(x["id"])
                    if x["id"] not in brutos:
                        brutos[x["id"]] = x
                        por_uf[uf] += 1
            # incompleto: página falhou, ou vieram menos registros que o total informado (ordem instável entre páginas)
            if not completo or (total and len(ids) < total):
                refazer.append((uf, mod, data_final))
        return refazer

    with ThreadPoolExecutor(a.threads) as ex:
        refazer = junta(ex.map(_coleta_uf_mod, pares))
    # Conferência: refaz (com menos conexões) o que veio incompleto, somando ao que já veio
    for rodada in (1, 2, 3):
        if not refazer:
            break
        log(f"conferência {rodada}: refazendo {len(refazer)} combinações UF x modalidade incompletas")
        with ThreadPoolExecutor(max(2, a.threads // 2)) as ex:
            refazer = junta(ex.map(_coleta_uf_mod, refazer))
    if refazer:
        log("ATENÇÃO: ainda incompletas: " + ", ".join(f"{u}/{MODALIDADES[m]}" for u, m, _ in refazer))
    agora_s = agora().strftime("%Y-%m-%dT%H:%M")
    abertas = [x for x in brutos.values() if x["fe"] > agora_s]
    log(f"coletadas {len(brutos)} | ainda abertas {len(abertas)} | " + " ".join(f"{u}:{por_uf[u]}" for u in ufs))

    # Itens (com cache entre coletas, para não buscar de novo o que não mudou)
    cache_p = os.path.join(a.dados, "itens_cache.json")
    cache = ler(cache_p, {})
    if a.itens == "todas":
        alvo = abertas
    elif a.itens == "nenhuma":
        alvo = []
    else:  # relevantes: só as que já passam pelo objeto (bem mais rápido)
        alvo = [x for x in abertas if _pre_relevante(x)]
    falta = [x for x in alvo if x["id"] not in cache]
    log(f"itens: {len(alvo)} licitações, {len(falta)} sem cache")
    with ThreadPoolExecutor(a.threads * 2) as ex:
        for n, (x, its) in enumerate(zip(falta, ex.map(itens_da_compra, falta)), 1):
            if its is not None:
                cache[x["id"]] = its
            if n % 1000 == 0:
                gravar(cache_p, cache)
                log(f"  itens {n}/{len(falta)}")
    gravar(cache_p, cache)
    for x in abertas:
        x["it"] = cache.get(x["id"], [])
        x["itok"] = x["id"] in cache
    abertas.sort(key=lambda x: x["fe"])
    gravar(os.path.join(saida, "abertas.json"), abertas)
    gravar(os.path.join(saida, "meta.json"), {"quando": agora().isoformat(timespec="minutes"), "ufs": ufs,
                                               "abertas": len(abertas), "segundos": round(time.time() - t0),
                                               "incompletas": [f"{u}/{MODALIDADES[m]}" for u, m, _ in refazer]})
    log(f"OK {saida}/abertas.json ({len(abertas)} abertas, {round(time.time() - t0)} s)")
    return saida


def _pre_relevante(x):
    o = R.norm(x["obj"])
    return bool(R.grupo(o) or R.objeto_generico(o) or any(re.search(p, o) for p, _ in R.PALAVRAS))


# ============================================================================
# 2) FILTRAR
# ============================================================================
def classificar(x, revisao):
    """Acrescenta: g (grupo), k (palavras), m (métricas), prod, fm (fixo mensal), sel (⭐), nota."""
    o = R.norm(x["obj"])
    its = x.get("it") or []
    txt_it = " ".join(R.norm(f"{i[1]} {i[2]}") for i in its)
    k = [rot for p, rot in R.PALAVRAS if re.search(p, o)]
    m = sorted({rot for p, rot in R.METRICAS if re.search(p, o + " " + txt_it)})
    fora = R.NAO_E_NOSSO.search(o) and not R.FORTES.search(o)
    g = None if fora else R.grupo(o)
    if g is None and not fora and R.objeto_generico(o):  # objeto genérico ("Serviços de TI"): usa também os itens
        g = R.grupo(o + " " + txt_it[:1500])
    if g is None and not fora and R.PALAVRAS_K.intersection(k) and "servic" in o:
        g = "K"
    # "produto" = a maior parte do valor (ou dos itens, sem valor) é material de verdade.
    # Item marcado "M" cuja descrição fala de serviço (suporte, hospedagem, horas...) conta como serviço.
    def material(i):
        return len(i) > 5 and i[5] == "M" and not R.ITEM_SERVICO.search(R.norm(f"{i[1]} {i[2]}"))
    v_m = sum(float(i[4] or 0) for i in its if material(i))
    v_t = sum(float(i[4] or 0) for i in its)
    n_m = sum(1 for i in its if material(i))
    prod = (v_m / v_t > 0.5) if v_t > 0 else (n_m > len(its) / 2 if its else False)
    mensais = [i for i in its if (R.UNID_MENSAL.search(i[1] or "") or R.PERFIL_MENSAL(i)) and not material(i)]
    fm = ""
    if not prod and mensais:
        def unid(i):
            u = (i[1] or "").lower()
            return "meses" if u in ("mês", "mes") and float(i[0] or 0) > 1 else u
        partes = [f"{qtd(i[0])} {unid(i)} × {brl(i[3]) if i[3] else 'sigiloso'}" for i in mensais[:3]]
        fm = " + ".join(partes) + (f" (+{len(mensais) - 3} itens)" if len(mensais) > 3 else "")
    elif not prod and ("FIXO MENSAL" in m or re.search(r"fixo mensal|manutencao mensal|servico mensal", o)):
        fm = "mensal (valor não informado no PNCP)"
    sel = bool(g and g in R.GRUPOS_SERVICO and not prod and not R.NAO_ESTRELA.search(o))
    nota = ""
    if x["id"] in revisao.get("excluir", {}):
        sel, nota = False, "excluída na revisão: " + revisao["excluir"][x["id"]]
    if x["id"] in revisao.get("incluir", {}):
        sel, nota = True, revisao["incluir"][x["id"]]
        g = g or "K"
    x.update(g=g, k=k, m=m, prod=prod, fm=fm if (sel and fm) else "", sel=sel, nota=nota)
    return x


def ultima_coleta(dados, antes_de=None):
    ds = sorted(d for d in glob.glob(os.path.join(dados, "*_*")) if os.path.exists(os.path.join(d, "abertas.json")))
    if antes_de:
        ds = [d for d in ds if os.path.abspath(d) < os.path.abspath(antes_de)]
    return ds[-1] if ds else None


def cmd_filtrar(a):
    base = a.base or ultima_coleta(a.dados)
    if not base:
        sys.exit("nenhuma coleta encontrada: rode 'coletar' antes")
    abertas = ler(os.path.join(base, "abertas.json"), [])
    revisao = ler(os.path.join(a.dados, "revisao.json"), {})
    rel = [x for x in (classificar(x, revisao) for x in abertas) if x["g"]]
    sel = [x for x in rel if x["sel"]]
    gravar(os.path.join(base, "relevantes.json"), rel)
    gravar(os.path.join(base, "selecionadas.json"), sel)

    # Mudanças em relação à coleta anterior
    ant = a.anterior or ultima_coleta(a.dados, antes_de=base)
    mud = {"novas": [], "sairam": [], "datas_mudaram": []}
    if ant:
        velhas = {x["id"]: x for x in ler(os.path.join(ant, "relevantes.json"), []) or []}
        if velhas:
            novas = {x["id"]: x for x in rel}
            mud["novas"] = [i for i in novas if i not in velhas]
            mud["sairam"] = [i for i in velhas if i not in novas and velhas[i]["fe"] > agora().strftime("%Y-%m-%dT%H:%M")]
            mud["datas_mudaram"] = [[i, velhas[i]["fe"], novas[i]["fe"]] for i in novas if i in velhas and velhas[i]["fe"] != novas[i]["fe"]]
    gravar(os.path.join(base, "mudancas.json"), mud)

    hoje = agora().date()
    am = (hoje + datetime.timedelta(days=1)).isoformat()
    sem = (hoje + datetime.timedelta(days=7)).isoformat()
    cg = Counter(x["g"] for x in rel)
    log(f"abertas {len(abertas)} | relevantes {len(rel)} | ⭐ {len(sel)} | fixo mensal {sum(1 for x in sel if x['fm'])}")
    log("grupos: " + " | ".join(f"{R.GRUPOS[g]} {cg[g]}" for g in R.GRUPOS if cg[g]))
    log(f"⭐ amanhã ({am}): {sum(1 for x in sel if x['fe'][:10] == am)} | ⭐ próximos 7 dias: {sum(1 for x in sel if x['fe'][:10] <= sem)}")
    if ant:
        log(f"desde {os.path.basename(ant)}: novas {len(mud['novas'])} | saíram {len(mud['sairam'])} | datas mudaram {len(mud['datas_mudaram'])}")
    return base


def escolher(base, quando=None, ids=None, so_estrela=True):
    lista = ler(os.path.join(base, "selecionadas.json" if so_estrela else "relevantes.json"), [])
    if ids:
        todos = {x["id"]: x for x in ler(os.path.join(base, "relevantes.json"), [])}
        return [todos[i] for i in ids if i in todos]
    hoje = agora().date()
    if quando in (None, "todas"):
        return lista
    if quando == "hoje":
        d0 = d1 = hoje
    elif quando == "amanha":
        d0 = d1 = hoje + datetime.timedelta(days=1)
    elif quando == "semana":
        d0, d1 = hoje, hoje + datetime.timedelta(days=7)
    else:
        d0 = d1 = datetime.date.fromisoformat(quando)
    return [x for x in lista if d0.isoformat() <= x["fe"][:10] <= d1.isoformat()]


# ============================================================================
# 3) DOCUMENTOS
# ============================================================================
def arquivos_pncp(x):
    r = http(f"{PNCP}/pncp-api/v1/orgaos/{x['cnpj']}/compras/{x['ano']}/{x['seq']}/arquivos") or []
    return [f for f in r if f.get("statusAtivo", True)]


EXT_ODF = {"text": ".odt", "spreadsheet": ".ods", "presentation": ".odp"}


def extensao(cabeca, titulo=""):
    """Extensão pelo conteúdo do arquivo. O título do PNCP muitas vezes vem sem ela, ou ela se
    perde quando o nome é cortado, e aí o arquivo não abre no celular. `cabeca` = bytes do arquivo
    (ou o caminho dele)."""
    if isinstance(cabeca, str):
        caminho = cabeca
        with open(caminho, "rb") as fh:
            cabeca = fh.read()
    b = cabeca[:8]
    ext_tit = os.path.splitext(titulo)[1].lower()
    if b.startswith(b"%PDF"):
        return ".pdf"
    if b.startswith(b"Rar!"):
        return ".rar"
    if b.startswith(b"7z\xbc\xaf"):
        return ".7z"
    if b.startswith(b"\xd0\xcf\x11\xe0"):
        return ext_tit if ext_tit in (".doc", ".xls", ".ppt") else ".doc"
    if b.startswith(b"PK"):
        try:
            import io
            nomes = zipfile.ZipFile(io.BytesIO(cabeca)).namelist()
            if "mimetype" in nomes:
                m = zipfile.ZipFile(io.BytesIO(cabeca)).read("mimetype").decode("ascii", "ignore")
                for k, e in EXT_ODF.items():
                    if m.endswith("opendocument." + k):
                        return e
            if "[Content_Types].xml" in nomes:
                for pre, e in (("word/", ".docx"), ("xl/", ".xlsx"), ("ppt/", ".pptx")):
                    if any(n.startswith(pre) for n in nomes):
                        return e
        except Exception:
            pass
        return ".zip"
    if b.startswith(b"\x89PNG"):
        return ".png"
    if b.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if b.lstrip()[:5].lower() in (b"<!doc", b"<html"):
        return ".html"
    return ext_tit if 2 <= len(ext_tit) <= 5 else ""


def nome_arquivo(chave, titulo, ext, n=90):
    """`chave_titulo.ext`, cortando o título e nunca a extensão."""
    base = titulo[: -len(ext)] if ext and titulo.lower().endswith(ext) else titulo
    return slug(f"{chave}_{base}", n - len(ext)) + ext


def _corrige_extensoes(d, ok):
    """Arquivos baixados antes desta correção: põe a extensão que faltava."""
    for chave, nome in list(ok["arquivos"].items()):
        p = os.path.join(d, nome)
        if not os.path.exists(p):
            continue
        ext = extensao(p, nome)
        if ext and not nome.lower().endswith(ext):
            novo = nome_arquivo(chave, nome.split("_", 1)[-1], ext)
            os.replace(p, os.path.join(d, novo))
            ok["arquivos"][chave] = novo


def baixar_docs(x, docs_dir):
    """Baixa os arquivos que ainda não estão na pasta. Devolve (pasta, lista_de_arquivos, novos)."""
    d = os.path.join(docs_dir, pasta_de(x))
    os.makedirs(d, exist_ok=True)
    ok = ler(os.path.join(d, ".ok"), {"arquivos": {}})
    _corrige_extensoes(d, ok)
    novos = 0
    for f in arquivos_pncp(x):
        chave = str(f.get("sequencialDocumento"))
        if chave in ok["arquivos"] and os.path.exists(os.path.join(d, ok["arquivos"][chave])):
            continue
        titulo = f.get("titulo") or f.get("tipoDocumentoNome") or "arquivo"
        url = f.get("url") or f.get("uri")
        dados = http(url, binario=True, timeout=180) if url else None
        if dados:
            nome = nome_arquivo(chave, titulo, extensao(dados, titulo))
            with open(os.path.join(d, nome), "wb") as fh:
                fh.write(dados)
            ok["arquivos"][chave] = nome
            novos += 1
    ok["quando"] = agora().isoformat(timespec="minutes")
    gravar(os.path.join(d, ".ok"), ok)
    return d, sorted(ok["arquivos"].values()), novos


def cmd_documentos(a):
    base = a.base or ultima_coleta(a.dados)
    lista = escolher(base, a.quando, a.ids)
    docs = os.path.join(a.dados, "docs")
    log(f"baixando documentos de {len(lista)} licitações em {docs}")
    with ThreadPoolExecutor(6) as ex:
        for x, (d, arqs, novos) in zip(lista, ex.map(lambda x: baixar_docs(x, docs), lista)):
            log(f"  {os.path.basename(d)}: {len(arqs)} arquivos ({novos} novos)")
    return lista


# ============================================================================
# 4) FICHA (texto do edital + trechos por assunto)
# ============================================================================
def _texto_pdf(path):
    """[(página, texto)]. Usa PyMuPDF; página sem texto vai para OCR (tesseract), se houver."""
    try:
        try:
            import pymupdf as fitz  # PyMuPDF (nome novo)
        except ImportError:
            import fitz  # PyMuPDF (nome antigo)
    except ImportError:
        if shutil.which("pdftotext"):
            r = subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True)
            return [(i + 1, t) for i, t in enumerate(r.stdout.decode("utf-8", "replace").split("\f"))]
        return []
    out = []
    try:
        doc = fitz.open(path)
    except Exception:
        return []
    tem_ocr = shutil.which("tesseract")
    for i, pg in enumerate(doc):
        t = pg.get_text()
        if len(t.strip()) < 40 and tem_ocr and i < 80:  # página digitalizada
            png = pg.get_pixmap(dpi=200).tobytes("png")
            r = subprocess.run(["tesseract", "stdin", "stdout", "-l", "por"], input=png, capture_output=True)
            t = r.stdout.decode("utf-8", "replace")
        out.append((i + 1, t))
    return out


def _xml_texto(b):
    t = re.sub(rb"<w:p[ >]|<text:p[ >]|</w:p>|</text:p>|<si>", b"\n", b)
    return html.unescape(re.sub(rb"<[^>]+>", b"", t).decode("utf-8", "replace"))


def extrair_texto(path, nome, tmp, nivel=0):
    """Lista de (arquivo, página, texto) de PDF, ZIP (inclusive aninhado), DOCX, ODT, XLSX, DOC/RTF."""
    with open(path, "rb") as f:
        cab = f.read(8)
    if cab.startswith(b"%PDF"):
        return [(nome, p, t) for p, t in _texto_pdf(path)]
    if cab.startswith(b"PK"):
        try:
            z = zipfile.ZipFile(path)
        except zipfile.BadZipFile:
            return []
        nomes = z.namelist()
        for interno in ("word/document.xml", "content.xml", "xl/sharedStrings.xml"):
            if interno in nomes:
                return [(nome, 1, _xml_texto(z.read(interno)))]
        if nivel >= 2:
            return []
        out = []
        for n in nomes:
            info = z.getinfo(n)
            if n.endswith("/") or info.file_size > 200e6:
                continue
            destino = os.path.join(tmp, slug(nome), slug(n.replace("/", "__"), 120))  # sem "../": nome achatado
            os.makedirs(os.path.dirname(destino), exist_ok=True)
            with open(destino, "wb") as fh:
                fh.write(z.read(n))
            out += extrair_texto(destino, f"{nome} › {n}", os.path.dirname(destino), nivel + 1)
        return out
    if cab.startswith(b"\xd0\xcf\x11\xe0") or cab.startswith(b"{\\rtf"):
        if shutil.which("soffice"):
            d = os.path.join(tmp, "conv_" + slug(nome))
            os.makedirs(d, exist_ok=True)
            subprocess.run(["soffice", "--headless", "--norestore", "--convert-to", "txt:Text", "--outdir", d, path],
                           capture_output=True, timeout=180)
            for fn in os.listdir(d):
                if fn.endswith(".txt"):
                    with open(os.path.join(d, fn), encoding="utf-8", errors="replace") as fh:
                        return [(nome, 1, fh.read())]
    return []


def trechos(paginas, n=3):
    """Para cada assunto de regras.ASSUNTOS: até n trechos (arquivo, página, texto, posição do termo)."""
    pri = re.compile(r"edital|termo|\btr\b|_tr|referencia|aviso|dispensa", re.I)
    paginas = sorted(paginas, key=lambda p: 0 if pri.search(p[0]) else 1)  # edital/TR primeiro
    out = {}
    for chave, _, padrao in R.ASSUNTOS:
        rx, achados, vistos, por_pag = re.compile(padrao), [], set(), Counter()
        for arq, pg, t in paginas:
            nt = R.norm_mesmo_tamanho(t)
            for m in rx.finditer(nt):
                ini = max(0, m.start() - 140)
                tr = " ".join(t[ini:m.start() + 420].split())
                if re.search(r"\.{6,}|_{6,}", tr) or len(tr) < 80:  # sumário / linha pontilhada
                    continue
                k = R.norm(" ".join(t[m.start():m.start() + 90].split()))
                if k in vistos or por_pag[(arq, pg)] >= 1:
                    continue
                vistos.add(k)
                por_pag[(arq, pg)] += 1
                antes = " ".join(t[ini:m.start()].split())
                achados.append((arq, pg, tr, len(antes) + (1 if antes and t[m.start() - 1].isspace() else 0)))
                if len(achados) >= n:
                    break
            if len(achados) >= n:
                break
        out[chave] = achados
    return out


def ficha_de(x, docs_dir, cache_dir):
    """Atualiza do PNCP e devolve tudo o que a ficha mostra."""
    c = http(f"{PNCP}/api/consulta/v1/orgaos/{x['cnpj']}/compras/{x['ano']}/{x['seq']}") or {}
    its = http(f"{PNCP}/api/pncp/v1/orgaos/{x['cnpj']}/compras/{x['ano']}/{x['seq']}/itens?pagina=1&tamanhoPagina=500") or []
    d, arqs, novos = baixar_docs(x, docs_dir)
    lista_arqs = arquivos_pncp(x)
    cache_p = os.path.join(cache_dir, pasta_de(x) + ".json")
    cache = ler(cache_p, {})
    if cache.get("arquivos") != arqs:  # só extrai de novo se os arquivos mudaram
        tmp = os.path.join(cache_dir, "_x", pasta_de(x))
        pags = []
        for fn in arqs:
            pags += extrair_texto(os.path.join(d, fn), fn, tmp)
        cache = {"arquivos": arqs, "paginas": pags}
        gravar(cache_p, cache)
    return {"x": x, "c": c, "itens": its, "arquivos": lista_arqs, "novos": novos, "pasta": os.path.basename(d),
            "trechos": trechos([tuple(p) for p in cache["paginas"]]), "npag": len(cache["paginas"])}


CSS = """
:root{--bg:#f6f7f9;--card:#fff;--fg:#1c2430;--mut:#5d6878;--line:#dde2e8;--acc:#0b5cad;--hl:#fff1b8;--ok:#eef6ee;--okl:#2e7d32;--warn:#b54708}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#11161d;--card:#18202a;--fg:#e4e9f0;--mut:#9aa6b5;--line:#2a3542;--acc:#6fb1ff;--hl:#5a4a00;--ok:#16261a;--okl:#7bcf80;--warn:#f0a060;color-scheme:dark}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
.w{max-width:1040px;margin:0 auto;padding:20px max(16px,env(safe-area-inset-left,0px)) 60px}
h1{font-size:1.5rem;margin:0 0 4px}h2{font-size:1.15rem;margin:26px 0 8px}h3{margin:0;font-size:1.05rem}h4{margin:16px 0 6px}
.mut{color:var(--mut);font-size:.88rem;margin:0}a{color:var(--acc)}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px;margin:14px 0}
.hd{display:flex;gap:12px;align-items:flex-start}.hd>div{min-width:0}.hr{background:var(--acc);color:var(--card);font-weight:700;border-radius:6px;padding:3px 8px}
dl{display:grid;grid-template-columns:minmax(120px,190px) 1fr;gap:4px 12px;margin:12px 0}dt{color:var(--mut);font-size:.88rem}dd{margin:0;min-width:0;overflow-wrap:anywhere}
@media (max-width:560px){dl{grid-template-columns:1fr}}
.tab{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:.86rem}th,td{border-bottom:1px solid var(--line);padding:6px;text-align:left;vertical-align:top}td.n{text-align:right;white-space:nowrap}
details{margin:6px 0}summary{cursor:pointer;font-weight:600}
ul.tr{list-style:none;padding:0}ul.tr li{border-left:3px solid var(--line);padding:2px 10px;margin:8px 0}ul.tr p{margin:0;font-size:.9rem}
mark{background:var(--hl);color:inherit}.src{font-size:.8rem;color:var(--mut)}
.res{background:var(--ok);border-left:4px solid var(--okl);border-radius:6px;padding:4px 14px}.tag{display:inline-block;border:1px solid var(--line);border-radius:99px;padding:0 8px;margin:2px 4px 2px 0;font-size:.8rem}
.warn{color:var(--warn);font-weight:600}
"""


def pagina_html(titulo, corpo):
    return (f"<!doctype html><html lang=pt-BR><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            f"<title>{E(titulo)}</title><style>{CSS}</style></head><body><div class=w>{corpo}</div></body></html>")


def html_ficha(f, resumo=None):
    x, c = f["x"], f["c"] or {}
    fe = c.get("dataEncerramentoProposta") or x["fe"]
    mudou = fe[:16] != x["fe"][:16]
    v = c.get("valorTotalEstimado") or x.get("v")
    linhas = "".join(
        f"<tr><td class=n>{i.get('numeroItem', '')}</td><td>{E(' '.join((i.get('descricao') or '').split()))}</td>"
        f"<td class=n>{qtd(i.get('quantidade'))}</td><td>{E(i.get('unidadeMedida') or '')}</td>"
        f"<td class=n>{'sigiloso' if i.get('orcamentoSigiloso') else brl(i.get('valorUnitarioEstimado'))}</td>"
        f"<td class=n>{'sigiloso' if i.get('orcamentoSigiloso') else brl(i.get('valorTotal'))}</td>"
        f"<td>{E(i.get('criterioJulgamentoNome') or '')}</td><td>{E(i.get('tipoBeneficioNome') or '')}</td></tr>"
        for i in sorted(f["itens"], key=lambda i: i.get("numeroItem", 0)))
    arqs = "".join(f"<li><a href='{E(a.get('url') or a.get('uri') or '')}' target=_blank rel=noopener>{E(a.get('titulo') or 'arquivo')}</a>"
                   f" <span class=mut>({E(a.get('tipoDocumentoNome') or '')}, publicado {dt_br(a.get('dataPublicacaoPncp'))})</span></li>"
                   for a in f["arquivos"])
    secoes = ""
    for chave, nome, _ in R.ASSUNTOS:
        g = f["trechos"].get(chave) or []
        if not g:
            secoes += f"<details><summary>{E(nome)} <span class=mut>(não localizado no texto)</span></summary></details>"
            continue
        li = "".join(f"<li><p>{E(t[:p])}<mark>{E(t[p:p + 60])}</mark>{E(t[p + 60:])}</p><span class=src>{E(a)}, pág. {pg}</span></li>"
                     for a, pg, t, p in g)
        secoes += f"<details><summary>{E(nome)} <span class=mut>({len(g)})</span></summary><ul class=tr>{li}</ul></details>"
    res = ("<div class=res><h4>Resumo do que pedem</h4><ul>" + "".join(f"<li>{E(r)}</li>" for r in resumo) + "</ul></div>") if resumo else ""
    novos = f" <span class=warn>· {f['novos']} documento(s) novo(s) baixado(s) agora</span>" if f["novos"] and f["novos"] < len(f["arquivos"]) else ""
    al = c.get("amparoLegal") or {}
    return f"""<article class=card id="{E(x['id'])}">
<div class=hd><span class=hr>{E(fe[11:16])}</span><div><h3>{E(x['mun'])}/{E(x['uf'])}: {E(x['org'])}</h3><p class=mut>{E(x.get('unidade') or '')}</p></div></div>
<dl><dt>Situação no PNCP</dt><dd><b>{E(c.get('situacaoCompraNome') or x.get('sit') or 'não informado')}</b>{' <span class=warn>⚠️ data mudou</span>' if mudou else ''}</dd>
<dt>Encerramento das propostas</dt><dd><b>{dt_br(fe)}</b> (Brasília)</dd><dt>Abertura das propostas</dt><dd>{dt_br(c.get('dataAberturaProposta') or x.get('ab'))}</dd>
<dt>Modalidade</dt><dd>{E(x['mod'])} nº {E(str(x['num']))} · processo {E(str(c.get('processo') or x.get('proc') or 'não informado'))}</dd>
<dt>Modo de disputa</dt><dd>{E(c.get('modoDisputaNome') or x.get('disputa') or 'não informado')}{' · registro de preços' if c.get('srp') else ''}</dd>
<dt>Amparo legal</dt><dd>{E((al.get('nome') or '') + ' — ' + (al.get('descricao') or ''))}</dd>
<dt>Valor estimado</dt><dd><b>{brl(v) if v else 'sigiloso / não informado'}</b></dd>
{f"<dt>Fixo mensal</dt><dd>💰 {E(x['fm'])}</dd>" if x.get('fm') else ''}
<dt>Objeto</dt><dd>{E(' '.join((c.get('objetoCompra') or x['obj']).split()))}</dd>
{f"<dt>Informação complementar</dt><dd>{E(' '.join(c['informacaoComplementar'].split()))}</dd>" if c.get('informacaoComplementar') else ''}
<dt>Links</dt><dd><a href="{E(x['lp'])}" target=_blank rel=noopener>PNCP</a>{f' · <a href="{E(c.get("linkSistemaOrigem") or x["ld"])}" target=_blank rel=noopener>portal da disputa</a>' if (c.get('linkSistemaOrigem') or x['ld']) else ''}</dd>
<dt>Pasta no ZIP</dt><dd><code>documentos/{E(f['pasta'])}/</code>{novos}</dd></dl>
{res}
<details open><summary>Itens ({len(f['itens'])})</summary><div class=tab><table><thead><tr><th>Nº</th><th>Descrição</th><th>Qtd</th><th>Unid.</th><th>Unitário</th><th>Total</th><th>Critério</th><th>ME/EPP</th></tr></thead><tbody>{linhas or '<tr><td colspan=8>Itens não publicados no PNCP</td></tr>'}</tbody></table></div></details>
<details><summary>Arquivos do edital ({len(f['arquivos'])})</summary><ul>{arqs}</ul></details>
<h4>Exigências e condições: trechos do edital</h4><p class=mut>Copiados do texto dos documentos ({f['npag']} páginas lidas), com arquivo e página. Confira sempre no edital.</p>{secoes}
</article>"""


def cmd_ficha(a):
    base = a.base or ultima_coleta(a.dados)
    lista = escolher(base, a.quando or "amanha", a.ids)
    if not lista:
        log("nenhuma licitação ⭐ para essa data")
        return None
    docs, cache = os.path.join(a.dados, "docs"), os.path.join(a.dados, "texto_cache")
    resumos = ler(os.path.join(a.dados, "resumos.json"), {})
    log(f"ficha de {len(lista)} licitações (baixando documentos novos e lendo os editais)…")
    fichas = [ficha_de(x, docs, cache) for x in lista]
    fichas.sort(key=lambda f: (f["c"].get("dataEncerramentoProposta") or f["x"]["fe"]))
    rot = a.quando if a.quando not in (None, "amanha") else (agora().date() + datetime.timedelta(days=1)).strftime("%d/%m/%Y")
    tabela = "".join(f"<tr><td><b>{E((f['c'].get('dataEncerramentoProposta') or f['x']['fe'])[11:16])}</b></td><td>{E(f['x']['mun'])}/{E(f['x']['uf'])}</td>"
                     f"<td>{E(f['x']['org'][:70])}</td><td>{E(f['x']['mod'][:22])}</td><td class=n>{brl(f['c'].get('valorTotalEstimado') or f['x'].get('v'))}</td>"
                     f"<td><a href='#{E(f['x']['id'])}'>ver</a></td></tr>" for f in fichas)
    corpo = (f"<h1>Pregões e disputas: {E(rot)}</h1><p class=mut>{len(fichas)} licitações ⭐. Dados do PNCP consultados em "
             f"{agora().strftime('%d/%m/%Y %H:%M')} (Brasília). Horários de Brasília.</p>"
             f"<div class=card><div class=tab><table><thead><tr><th>Hora</th><th>Cidade</th><th>Órgão</th><th>Modalidade</th><th>Valor</th><th></th></tr></thead><tbody>{tabela}</tbody></table></div></div>"
             + "".join(html_ficha(f, resumos.get(f["x"]["id"])) for f in fichas)
             + "<p class=mut>Fonte: PNCP. O que não está no PNCP ou no edital aparece como “não informado” ou “não localizado”.</p>")
    saida = os.path.join(base, "entrega")
    os.makedirs(saida, exist_ok=True)
    nome = "ficha_" + slug(rot.replace("/", "-"))
    hp = os.path.join(saida, nome + ".html")
    with open(hp, "w", encoding="utf-8") as fh:
        fh.write(pagina_html(f"Pregões {rot}", corpo))
    zp = os.path.join(saida, nome + "_documentos.zip")
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(hp, "LEIA_PRIMEIRO_ficha.html")
        for f in fichas:
            d = os.path.join(docs, f["pasta"])
            for fn in sorted(os.listdir(d)):
                if not fn.startswith("."):
                    z.write(os.path.join(d, fn), f"documentos/{f['pasta']}/{fn}")
    log(f"OK {hp}\nOK {zp} ({round(os.path.getsize(zp) / 1e6, 1)} MB)")
    return hp


# ============================================================================
# 5) ENTREGAR (relatório, planilha, calendário, ZIPs)
# ============================================================================
LOTES = [(2, "1_proximos_2_dias"), (7, "2_ate_7_dias"), (30, "3_ate_30_dias"), (60, "4_31_a_60_dias"), (99999, "5_depois")]


def lote_de(x):
    dias = (datetime.date.fromisoformat(x["fe"][:10]) - agora().date()).days
    return next(n for lim, n in LOTES if dias <= lim)


def _ics_txt(s):
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _ics_dobra(linha):
    b, out = linha.encode("utf-8"), []
    while len(b) > 74:
        corte = 74
        while corte > 0 and (b[corte] & 0xC0) == 0x80:  # não corta no meio de um caractere UTF-8
            corte -= 1
        out.append(b[:corte].decode("utf-8"))
        b = b" " + b[corte:]
    out.append(b.decode("utf-8"))
    return "\r\n".join(out)


def calendario_ics(lista):
    ev = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//busca-entrega//licitacoes//PT", "CALSCALE:GREGORIAN", "X-WR-CALNAME:Licitações ⭐"]
    carimbo = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for x in lista:
        ini = datetime.datetime.fromisoformat(x["fe"]).replace(tzinfo=BRT).astimezone(datetime.timezone.utc)
        fim = ini + datetime.timedelta(hours=1)
        desc = f"{x['obj'][:400]}\nValor: {brl(x.get('v'))}\n{('Fixo mensal: ' + x['fm'] + chr(10)) if x.get('fm') else ''}PNCP: {x['lp']}\nDisputa: {x.get('ld') or 'não informado'}"
        ev += ["BEGIN:VEVENT", f"UID:{slug(x['id'])}@busca-entrega", f"DTSTAMP:{carimbo}",
               f"DTSTART:{ini.strftime('%Y%m%dT%H%M%SZ')}", f"DTEND:{fim.strftime('%Y%m%dT%H%M%SZ')}",
               _ics_dobra(f"SUMMARY:{_ics_txt(x['fe'][11:16] + ' ' + x['mun'] + '/' + x['uf'] + ' – ' + x['org'][:60])}"),
               _ics_dobra(f"DESCRIPTION:{_ics_txt(desc)}"), _ics_dobra(f"URL:{x['lp']}"),
               "BEGIN:VALARM", "ACTION:DISPLAY", "DESCRIPTION:Licitação amanhã", "TRIGGER:-P1D", "END:VALARM",
               "BEGIN:VALARM", "ACTION:DISPLAY", "DESCRIPTION:Licitação em 2 horas", "TRIGGER:-PT2H", "END:VALARM", "END:VEVENT"]
    ev.append("END:VCALENDAR")
    return "\r\n".join(ev) + "\r\n"


def cartao(x, com_zip=True):
    its = x.get("it") or []
    tab = "".join(f"<tr><td class=n>{qtd(i[0])}</td><td>{E(i[1] or '')}</td><td>{E((i[2] or '')[:170])}</td>"
                  f"<td class=n>{'sigiloso' if (len(i) > 6 and i[6]) else brl(i[3])}</td><td class=n>{'sigiloso' if (len(i) > 6 and i[6]) else brl(i[4])}</td></tr>"
                  for i in its[:15])
    mais = f"<tr><td colspan=5 class=mut>+{len(its) - 15} itens no PNCP</td></tr>" if len(its) > 15 else ""
    tags = "".join(f"<span class=tag>✔ {E(m)}</span>" for m in x.get("m", [])) + "".join(f"<span class=tag>🔑 {E(k)}</span>" for k in x.get("k", []))
    return f"""<article class=card><div class=hd><span class=hr>{E(x['fe'][11:16])}</span><div><h3>{E(x['mun'])}/{E(x['uf'])}: {E(x['org'])}</h3>
<p class=mut>{E(R.GRUPOS.get(x['g'], ''))}</p></div></div><div>{tags}</div>
<dl><dt>Encerra</dt><dd><b>{dt_br(x['fe'])}</b></dd><dt>Valor</dt><dd>{brl(x.get('v')) if x.get('v') else 'sigiloso / não informado'}</dd>
{f"<dt>Fixo mensal</dt><dd>💰 {E(x['fm'])}</dd>" if x.get('fm') else ''}<dt>Serviço</dt><dd>{E(x['obj'][:600])}{f' <i>({E(x["nota"])})</i>' if x.get('nota') else ''}</dd>
<dt>Modalidade</dt><dd>{E(x['mod'])} {E(str(x['num']))}</dd><dt>Links</dt><dd><a href="{E(x['lp'])}" target=_blank rel=noopener>PNCP</a>{f' · <a href="{E(x["ld"])}" target=_blank rel=noopener>disputa</a>' if x.get('ld') else ''}</dd>
{f"<dt>Documentos</dt><dd><code>documentos_{lote_de(x)}.zip › {E(pasta_de(x))}/</code></dd>" if com_zip else ''}</dl>
{f"<details><summary>Itens ({len(its)})</summary><div class=tab><table><thead><tr><th>Qtd</th><th>Unid.</th><th>Item</th><th>Unitário</th><th>Total</th></tr></thead><tbody>{tab}{mais}</tbody></table></div></details>" if its else ''}
</article>"""


def cmd_entregar(a):
    base = a.base or ultima_coleta(a.dados)
    lista = sorted(escolher(base, a.quando, a.ids), key=lambda x: x["fe"])
    saida = os.path.join(base, "entrega")
    os.makedirs(saida, exist_ok=True)
    docs = os.path.join(a.dados, "docs")
    if a.zip:
        with ThreadPoolExecutor(6) as ex:
            list(ex.map(lambda x: baixar_docs(x, docs), lista))
    # Relatório
    cg = Counter(x["g"] for x in lista)
    kpis = " · ".join(f"{R.GRUPOS[g]} <b>{cg[g]}</b>" for g in R.GRUPOS if cg[g])
    dias, corpo_dias = {}, ""
    for x in lista:
        dias.setdefault(x["fe"][:10], []).append(x)
    for d, xs in dias.items():
        dd = datetime.date.fromisoformat(d)
        corpo_dias += f"<h2>{['seg', 'ter', 'qua', 'qui', 'sex', 'sáb', 'dom'][dd.weekday()]}, {dd.strftime('%d/%m/%Y')} · {len(xs)}</h2>" + "".join(cartao(x, a.zip) for x in xs)
    corpo = (f"<h1>Licitações ⭐ — serviços nas nossas linhas</h1><p class=mut>{len(lista)} licitações, sem produto e sem locação. "
             f"Coleta: {E(os.path.basename(base))}. Fixo mensal: {sum(1 for x in lista if x.get('fm'))}.</p><p>{kpis}</p>"
             f"<p class=mut>Acompanham: calendario.ics (aviso 1 dia e 2 horas antes), planilha.csv e os documentos em ZIPs por período.</p>{corpo_dias}")
    with open(os.path.join(saida, "relatorio.html"), "w", encoding="utf-8") as fh:
        fh.write(pagina_html("Licitações ⭐", corpo))
    # Calendário
    with open(os.path.join(saida, "calendario.ics"), "w", encoding="utf-8", newline="") as fh:
        fh.write(calendario_ics(lista))
    # Planilha
    with open(os.path.join(saida, "planilha.csv"), "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["Encerra", "Hora", "Cidade", "UF", "Órgão", "Grupo", "Valor estimado", "Fixo mensal", "Métricas", "Serviço",
                    "Modalidade", "Número", "Itens (qtd × unitário)", "Link PNCP", "Link disputa", "Pasta dos documentos"])
        for x in lista:
            its = " | ".join(f"{qtd(i[0])} {i[1]} × {brl(i[3]) if i[3] else 'sigiloso'}: {(i[2] or '')[:70]}" for i in (x.get("it") or [])[:4])
            w.writerow([dt_br(x["fe"])[:10], x["fe"][11:16], x["mun"], x["uf"], x["org"], R.GRUPOS.get(x["g"], "").split(" ", 1)[-1],
                        f"{x['v']:.2f}".replace(".", ",") if x.get("v") else "sigiloso/não informado", x.get("fm", ""), ", ".join(x.get("m", [])),
                        x["obj"], x["mod"], x["num"], its, x["lp"], x.get("ld", ""), pasta_de(x)])
    # ZIPs por período
    if a.zip:
        por_lote = {}
        for x in lista:
            por_lote.setdefault(lote_de(x), []).append(x)
        for nome, xs in por_lote.items():
            zp = os.path.join(saida, f"documentos_{nome}.zip")
            with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
                for p in ("relatorio.html", "calendario.ics", "planilha.csv"):
                    z.write(os.path.join(saida, p), p)
                for x in xs:
                    d = os.path.join(docs, pasta_de(x))
                    for fn in sorted(os.listdir(d)) if os.path.isdir(d) else []:
                        if not fn.startswith("."):
                            z.write(os.path.join(d, fn), f"documentos/{pasta_de(x)}/{fn}")
            log(f"OK {zp} ({len(xs)} licitações, {round(os.path.getsize(zp) / 1e6, 1)} MB)")
    log(f"OK {saida}/relatorio.html, calendario.ics, planilha.csv ({len(lista)} licitações)")
    return saida


# ============================================================================
# 6) PAINEL
# ============================================================================
def cmd_painel(a):
    """App com três opções (📅 Hoje, 📌 Amanhã, 🔎 Buscar) — o código está em app_painel.py."""
    import app_painel
    base = a.base or ultima_coleta(a.dados)
    rel = ler(os.path.join(base, "relevantes.json"), [])
    abertas = ler(os.path.join(base, "abertas.json"), [])
    meta = ler(os.path.join(base, "meta.json"), {})
    p = app_painel.gerar(rel, abertas, meta, base, separar=getattr(a, "separar", False))
    log(f"OK {p} ({len(rel)} nas nossas linhas, {len(abertas)} abertas para a busca em tudo)")
    return p


# ============================================================================
# 7) TUDO
# ============================================================================
def cmd_tudo(a):
    a.base = cmd_coletar(a)
    a.anterior = None
    cmd_filtrar(a)
    a.quando, a.ids, a.zip = "semana", None, True
    cmd_entregar(a)
    a.quando = "amanha"
    cmd_ficha(a)
    cmd_painel(a)


def main():
    if sys.version_info < (3, 12):
        sys.exit("precisa de Python 3.12 ou mais novo")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--dados", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "dados"), help="pasta de dados")
    sp = p.add_subparsers(dest="cmd", required=True)

    def comum(s, quando=True):
        s.add_argument("--base", help="pasta da coleta (padrão: a mais recente)")
        if quando:
            s.add_argument("--quando", help="hoje | amanha | semana | todas | AAAA-MM-DD")
            s.add_argument("--ids", nargs="*", help="números de controle PNCP específicos")

    for nome in ("coletar", "tudo"):
        s = sp.add_parser(nome)
        s.add_argument("--ufs", help="ex.: MG,SP (padrão: todas)")
        s.add_argument("--itens", choices=["relevantes", "todas", "nenhuma"], default="relevantes")
        s.add_argument("--threads", type=int, default=6)
        s.add_argument("--saida")
        s.set_defaults(fn=cmd_coletar if nome == "coletar" else cmd_tudo)
    s = sp.add_parser("filtrar")
    comum(s, False)
    s.add_argument("--anterior", help="coleta anterior para comparar")
    s.set_defaults(fn=cmd_filtrar)
    s = sp.add_parser("documentos")
    comum(s)
    s.set_defaults(fn=cmd_documentos)
    s = sp.add_parser("ficha")
    comum(s)
    s.set_defaults(fn=cmd_ficha)
    s = sp.add_parser("entregar")
    comum(s)
    s.add_argument("--zip", action="store_true", help="baixar documentos e montar ZIPs por período")
    s.set_defaults(fn=cmd_entregar)
    s = sp.add_parser("painel")
    comum(s, False)
    s.add_argument("--separar", action="store_true", help="grava as abertas em todas.json (página mais leve, precisa de http)")
    s.set_defaults(fn=cmd_painel)
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
