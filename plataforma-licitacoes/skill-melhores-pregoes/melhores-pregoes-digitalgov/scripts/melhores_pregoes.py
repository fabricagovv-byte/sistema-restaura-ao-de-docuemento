#!/usr/bin/env python3
"""Melhores pregões DigitalGov: coleta no PNCP, filtro rigoroso, palavras-chave e nota de 0 a 10.

Fonte única: API pública oficial do PNCP (pncp.gov.br). Sem login, sem CAPTCHA, sem contornar
bloqueios. O que o PNCP não informa sai como "sigiloso" ou "não informado". Nada é inventado.

uso:
  python3 melhores_pregoes.py                        # Brasil inteiro, todas as abertas
  python3 melhores_pregoes.py --hoje                 # só as que fecham hoje
  python3 melhores_pregoes.py --amanha               # só as que fecham amanhã
  python3 melhores_pregoes.py --semana               # as que fecham nos próximos 7 dias
  python3 melhores_pregoes.py --ate 2027-01-15       # as que fecham até essa data
  python3 melhores_pregoes.py --ufs MG,SP            # só esses estados (coleta mais rápida)
  python3 melhores_pregoes.py --palavra "digitalização"   # só as que têm essa palavra-chave
  python3 melhores_pregoes.py --abertas pasta/abertas.json  # reusa uma coleta já feita

Grava em --saida (padrão: ./saida_AAAA-MM-DD_HHMM):
  melhores.md    lista pronta para o chat (ranking pela nota + separação por palavra-chave, link em cada uma)
  aprovadas.csv  todas as que passaram no filtro, com nota, motivos, itens e links (abre no Excel)
  fora.csv       as que tinham palavra-chave mas saíram no filtro, com o motivo
  resultado.json os mesmos dados em JSON
"""
import argparse
import csv
import datetime
import json
import os
import re
import sys
from collections import Counter

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import regras as R  # noqa: E402
import busca_entrega as B  # noqa: E402

BRT = datetime.timezone(datetime.timedelta(hours=-3))
n = R.norm

# ---------------------------------------------------------------------------
# Filtro rigoroso (regras de 27/12/2026)
# ---------------------------------------------------------------------------
SAAS = re.compile(r"\bsaas\b|software como (um )?servico|software as a service|\bxaas\b")
MICRO = re.compile(r"microfilm")
COMODATO = re.compile(r"comodato|locacao de (equipamentos|computador|notebook|impressora|multifuncion|scanner|servidor|tablet)")
CRED_PF = re.compile(r"credenciamento[^.;]{0,120}(pessoas? fisicas?|\bmei\b|microempreendedor|profissionais? autonomos?)")
LIC_ITEM = re.compile(r"licenc|subscri|assinatura|cessao de (uso|direito)|direito de uso|locacao (mensal )?(de|do) (sistema|software|solucao|plataforma)")
RAMO_ITEM = re.compile(r"digitaliza(?!dor)|indexa|\bocr\b|\bust\b|ponto de funcao|desenvolvimento|manutencao (corretiva|evolutiva|adaptativa|perfectiva)|"
                       r"sustentacao|horas? tecnic|organizacao (de|do|da)? ?(acervo|arquivo|documen)|gestao documental|tratamento documental|higieniza(cao|r)? (de |do |da |dos |das )?(documentos|acervo|processos|arquivo|livros|prontuarios)")
NUVEM_LOTE = re.compile(r"nuvem|\bcloud\b|hospedagem|data ?center")
IMPR = re.compile(r"impressao,? (e )?copia|copia,? (e )?impressao|servicos? (continuos? |continuados? )?de impressao|outsourcing|reprografia|copiadora|multifuncion|produtos? graficos?|materia(l|is) graficos?|servicos? graficos?|\bgrafica\b|confeccao de (impressos|carimbos|banners)")
SUPORTE_HORA = re.compile(r"sem fornecimento de pecas|horas? tecnicas? de (servicos de )?(manutencao e )?suporte")
EQUIP2 = re.compile(r"hiperconvergen|exadata|appliance|\bstorage\b|painel de led|paineis de led|led modular|telao|\bnotebooks?\b|computadores|^(fornecimento de |aquisicao de )?(scanners?|impressoras?|nobreaks?|switch(es)?|servidores de rede)\b")
AQUIS = re.compile(r"^(registro de precos?( para| de)?( a| o)?( futura| eventual| e| futuras| eventuais)* )?(aquisicao|compra|fornecimento de (equipamentos|materiais|materias|insumos|produtos))\b|^materia(l|is) de consumo")
SERV_NOSSO = re.compile(r"\bservicos?\b|prestacao de servico|desenvolvimento de|manutencao (corretiva|evolutiva|de sistema)")
GARANTIA = re.compile(r"extensao de garantia|garantia do fabricante|renovacao (de |das |da |do )?(subscric|licenc|garantia|suporte)")
OUTROS_FORA = re.compile(r"rede eletrica|eletrific|subestac|traducao|interpretacao de (libras|idiomas)|legendagem|comunicacao (social|institucional)|publicidade|propaganda|"
                         r"marketing|assessoria de imprensa|organizacao de eventos|radiolog|radiograf|raio[- ]?x|assistencia a saude|profissionais (liberais|de saude|da saude)|plantoes|medicos|profissionais para|area da saude|concessao de descontos|fiscalizacao (eletronica )?de (velocidade|transito)|infracoes de transito|radares?\b|manutencao preventiva e corretiva (de |dos |em )?equipamentos de informatica|instituic(ao|oes) de ensino superior|bolsas? de estudos?|realizacao de eventos|estruturas? (para|destinad[oa]s a) (realizacao de )?eventos|\bpalcos?\b|pneus?\b|borracharia|projetos? (de )?(arquitetura|arquitetonicos?)|geotecnia")
FORTES2 = re.compile(r"digitaliza(?!dor)|gestao documental|\bged\b|indexa|arquivo (publico|municipal|central|geral)|\bust\b|pontos? de funcao|fabrica de software|"
                     r"desenvolvimento[^.;]{0,40}(sistema|software)|sustentacao (de|do|dos) (sistema|software)|(software|sistema informatizado|prontuario eletronico)[^.;]{0,60}saude|"
                     r"pesquisas? (de (opiniao|satisfacao|clima|demanda|campo)|quantitativ|qualitativ|eleitora)")

# ---------------------------------------------------------------------------
# Palavras-chave (as mesmas 22 do painel; ⭐ Guardada fica no painel)
# o = objeto + informação complementar; t = descrição dos itens; u = unidades dos itens
# ---------------------------------------------------------------------------
DOC = ("📄 Digitalização", "🔎 Indexação", "🗂️ Organização documental", "🗃️ Gestão documental / GED")
SW = ("💻 Desenvolvimento de software", "🛠️ Manutenção de software", "🔧 Sustentação de software", "🏭 Fábrica de software")
RX = {
    "📄 Digitalização": (r"digitaliza(?!dor)", "ot"),
    "🔎 Indexação": (r"indexa|\bocr\b", "ot"),
    "🗂️ Organização documental": (r"organizacao (de |do |da |dos )?(acervo|arquivo|documen)|tratamento (tecnico|documental|de acervo)|arquivistic|higieniza(cao|r)? (de |do |da |dos |das )?(documentos|acervo|processos|arquivo|livros|prontuarios)|gestao de arquivo|arquivo (publico|municipal|central|geral)|servicos? (tecnicos? )?(mensal )?(especializados? )?em arquivo", "ot"),
    "🗃️ Gestão documental / GED": (r"\bged\b|gestao documental|gestao de documentos|gerenciamento eletronico de documentos|gestao eletronica de documentos|\becm\b", "ot"),
    "💻 Desenvolvimento de software": (r"desenvolvimento[^.;]{0,60}(sistema|software|aplicativ|aplicac|portal|soluc|plataforma)|fabrica de software|implementacao agil", "ot"),
    "🛠️ Manutenção de software": (r"manutenc(ao|oes) (corretiva|evolutiva|adaptativa|perfectiva)[^.;]{0,120}(sistema|software|aplica|solucao|portal|plataforma|\berp\b|modulos)|manutencao (de|do|dos) (sistema|software)|manutencao[^.;]{0,60}(software|aplicac|solucoes de software)", "ot"),
    "🔧 Sustentação de software": (r"sustentacao[^.;]{0,40}(sistema|software|aplica|soluc|ambiente|erp|modulos|plataforma|portal|ecossistema)", "o"),
    "🏭 Fábrica de software": (r"fabrica de software", "o"),
    "🏃 Sprint": (r"\bsprints?\b", "otu"),
    "🎧 Service desk": (r"service desk|help ?desk|central de servicos|central de atendimento", "o"),
    "📊 BI / dados / IA": (r"business intelligence|\bbi\b|inteligencia artificial|ciencia de dados|analise de dados|painei?s? de (indicadores|gestao)|dashboards?|big data|data warehouse", "o"),
    "☁️ Nuvem / data center": (r"nuvem|\bcloud\b|data ?center|hospedagem|\biaas\b|\bpaas\b|\bsaas\b|software como servico|colocation", "o"),
    "🏥 Sistema / software de saúde": (r"(software|sistemas? (informatizado|de gestao|web|integrado)|prontuario eletronico|plataforma)[^.;]{0,60}saude|saude[^.;]{0,60}(software|prontuario eletronico|sistemas? (de gestao|informatizado))|e-sus", "o"),
    "🔬 Pesquisa": (r"\bpesquisas? (de (satisfacao|campo|opiniao|mercado|demanda|clima|transito|origem|avaliacao)|quantitativ|qualitativ|eleitora|estatistic|censitari|domiciliar)", "o"),
}
ORDEM = ["📄 Digitalização", "🔎 Indexação", "🗂️ Organização documental", "🗃️ Gestão documental / GED", "💻 Desenvolvimento de software",
         "🛠️ Manutenção de software", "🔧 Sustentação de software", "🏭 Fábrica de software", "🧮 UST (a unidade do item é UST)",
         '🧮 Provável UST (unidade "serviço técnico": confirmar no edital)', "🧮 Ponto de função (a unidade do item é PF)", "🏃 Sprint",
         "⏱️ Horas técnicas (cobradas por hora nos itens)", "💰 Fixo mensal", "🖥️ TIC (suporte e infraestrutura de TI)", "🎧 Service desk",
         "📊 BI / dados / IA", "☁️ Nuvem / data center", "🧭 Consultoria TIC", "🏥 Sistema / software de saúde", "🎓 EAD / aulas online", "🔬 Pesquisa"]
U_UST = re.compile(r"\bust\b|\bu\.s\.t\b|unidades? de servicos? tecnicos?")
U_PROV = re.compile(r"^(und|un|unid)\.? servicos? tecnicos?|^servicos? tecnicos?")
U_PF = re.compile(r"pontos? de funcao|\bpf\b|\bp\.f\b")  # "ponto de rede" nao e ponto de funcao
U_HORA = re.compile(r"^h$|^hr|hora|\bhst\b|homem")
U_MES = re.compile(r"\bmes\b|meses|mensal")

# Nota: peso da linha principal (o mesmo das abas "Melhores" e "Mais qualidade" do painel)
PESO = [("📄", 10, "Digitalização"), ("🔎", 9, "Indexação"), ("🗂️", 9, "Organização documental"), ("🗃️", 9, "Gestão documental/GED"),
        ("💻", 8.5, "Desenvolvimento de software"), ("🏭", 8.5, "Fábrica de software"), ("🛠️", 8, "Manutenção de software"),
        ("🔧", 8, "Sustentação de software"), ("🧮 UST", 8, "UST"), ("🧮 Ponto", 8, "Ponto de função"), ("🧮 Provável", 7, "Provável UST"),
        ("🏃", 7, "Sprint"), ("⏱️", 7, "Horas técnicas"), ("🎓", 6.5, "EAD/aulas online"), ("🧭", 6, "Consultoria TIC"),
        ("🏥", 6, "Sistema de saúde"), ("📊", 6, "BI/dados/IA"), ("🔬", 6, "Pesquisa"), ("💰", 5.5, "Fixo mensal"), ("🎧", 5, "Service desk"),
        ("🖥️", 4.5, "TIC"), ("☁️", 4, "Nuvem/SaaS")]
PAI = {"🏭": "💻", "🔧": "🛠️", "🗃️": "🗂️"}
METRICA = re.compile(r"\bust\b|servico tecnico|ponto|funcao|\bpf\b|imagem|imagens|\bimg\b|folha|pagina|\bmes\b|meses|mensal|hora|\bh\b|sprint|perfil|posto|documento|caixa|metro|\bml\b|processo|prontuario")


def peso(c):
    for k, (p, w, nome) in enumerate(PESO):
        if c.startswith(p):
            return w, nome, p, -k
    return 0, "", "", 0


def brl(v):
    if not v:
        return "sigiloso"
    return "R$ " + f"{float(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def curto(s, k):
    s = re.sub(r"^\[[^\]]*\]\s*-?\s*", "", " ".join((s or "").split()))
    return s if len(s) <= k else s[:k].rsplit(" ", 1)[0] + "…"


def brl_curto(v):
    if not v:
        return "sigiloso"
    v = float(v)
    if v >= 1e6:
        return f"R$ {v / 1e6:.1f} mi".replace(".", ",")
    return f"R$ {round(v / 1e3):.0f} mil" if v >= 1e3 else brl(v)


def dt(fe):
    if not fe or fe[:4] >= "2090":
        return "sem prazo"
    return f"{fe[8:10]}/{fe[5:7]}/{fe[2:4]} {fe[11:16]}"


def material(i):
    return len(i) > 5 and i[5] == "M" and not R.ITEM_SERVICO.search(n(f"{i[1]} {i[2]}"))


def avaliar(x, agora, urgencia=True):
    """Devolve (aprovada?, motivo_fora, cats, alertas, por_que, linha, nota, pts)."""
    obj = n(re.sub(r"^\[[^\]]*\]\s*-?\s*", "", x["obj"]))
    o = obj + " " + n(x.get("info"))
    its = [list(i) + [None] * (7 - len(i)) for i in (x.get("it") or [])]
    t = " ".join(n(i[2]) for i in its)
    us = [n(i[1]) for i in its]
    B.classificar(x, {})
    g = x.get("g")
    # 1) exclusões
    def fora(m):
        return False, m, [], [], [], "", 0, 0
    if MICRO.search(o):
        return fora("microfilme")
    if g == "P" or IMPR.search(obj):
        return fora("impressão")
    if g == "Q" or (EQUIP2.search(obj) and not SUPORTE_HORA.search(o)) or (AQUIS.search(obj) and not SERV_NOSSO.search(obj)):
        return fora("equipamento/produto")
    if g == "F" or (R.TELECOM.search(obj) and not FORTES2.search(obj)):
        return fora("internet/telefonia")
    if COMODATO.search(obj):
        return fora("locação de equipamento/comodato")
    if GARANTIA.search(obj):
        return fora("garantia ou renovação de licença")
    if CRED_PF.search(o):
        return fora("credenciamento só de pessoa física/MEI")
    generico = len(obj) < 45 and not FORTES2.search(obj)  # objeto vago ("Prestação de Serviços"): decide pelos itens
    m = R.NAO_E_NOSSO.search(obj) or OUTROS_FORA.search(obj) or (generico and OUTROS_FORA.search(" ".join(n(i[2]) for i in (x.get("it") or [])[:30])))
    if m and not FORTES2.search(obj):
        return fora("fora do ramo")
    # no Portal de Compras Publicas (muito no RS) "UST" e so "unidade de servico": banco, cacamba, leiloeiro... nao e TI
    if re.search(r"instituic\w* financeir|servicos? bancari|cooperativas? de credito|cacambas?|leiloeir", obj) and not FORTES2.search(obj):
        return fora("não é da nossa linha")
    us0 = [n(i[1]) for i in its]
    # UST/PF só conta com contexto de TI: há prefeituras que chamam qualquer serviço (pneu, maquiagem, colheita) de "UST"
    ctx_ti = re.search(r"tecnolog|sistema|software|informat|\bti\b|\btic\b|suporte tecnico|desenvolviment|dados|digitaliz|document|nuvem|servidor|seguranca da informacao|\bredes?\b|por demanda", t + " " + obj)
    unid_nossa = bool(ctx_ti) and any(U_UST.search(u) or U_PF.search(u) for u in us0)
    if not ctx_ti and not FORTES2.search(obj) and any(U_UST.search(u) or U_PF.search(u) for u in us0):
        return fora("não é da nossa linha")  # "UST" de decoração, pneu, colheita...
    itens_nossos = FORTES2.search(t) and re.search(r"servic", obj) and re.search(r"tecnolog|sistema|software|solucao|plataforma|informat|documen|arquiv|apoio tecnico|\bti\b|\btic\b", obj)
    if g is None and not (FORTES2.search(obj) or re.search(RX["🔬 Pesquisa"][0], obj) or unid_nossa or itens_nossos
                          or (R.objeto_generico(obj) and FORTES2.search(t))):
        return fora("fora do ramo")
    m = R.NAO_ESTRELA.search(obj)
    if m and m.group(0) not in ("whatsapp", "sms", "bem-estar"):
        return fora("não é da nossa linha (" + m.group(0) + ")")
    servico_puro = re.search(r"central de servicos|service ?desk|servicos? tecnicos? (continuados|especializados)|mao de obra|postos? de trabalho|suporte tecnico (de|aos) (1|primeiro|usuarios)", obj)
    saas = bool((g == "L" or R.LICENCA_FORTE.search(obj)) and not R.DOCUMENTAL.search(obj) and not R.SOFTWARE_FORTE.search(obj)
                and not (servico_puro and not R.LICENCA_FORTE.search(obj)))
    if saas and not SAAS.search(o + " " + t):
        return fora("licença/locação sem SaaS")
    v = x.get("v") or 0
    if 0 < v < 1000:
        return False, f"valor simbólico ({brl(v)})", [], [], [], "", 0, 0
    v_t = sum(float(i[4] or 0) for i in its)
    v_m = sum(float(i[4] or 0) for i in its if material(i))
    pm = v_m / v_t if v_t else (sum(1 for i in its if material(i)) / len(its) if its else 0)
    if pm > 0.30:
        return False, f"material {round(pm * 100)}% do valor", [], [], [], "", 0, 0
    # 2) palavras-chave
    cats = []
    for k in ORDEM:
        if k in RX:
            rx, onde = RX[k]
            alvo = (o if "o" in onde else "") + " " + (t if "t" in onde else "") + " " + (" ".join(us) if "u" in onde else "")
            if re.search(rx, alvo):
                cats.append(k)
    if saas:  # SaaS (sistema) não conta como serviço de software
        cats = [c for c in cats if c not in SW]
    if any(U_UST.search(u) for u in us):
        cats.append(ORDEM[8])
    elif any(U_PROV.search(u) for u in us) and (g or "") in "MT":
        cats.append(ORDEM[9])
    if any(U_PF.search(u) for u in us) and not any(U_UST.search(u) for u in us):
        cats.append(ORDEM[10])
    if any(U_HORA.search(u) for u in us):
        cats.append(ORDEM[12])
    if x.get("fm") or any(U_MES.search(u) for u, i in zip(us, its) if not material(i)) or re.search(r"fixo mensal", o):
        cats.append(ORDEM[13])
    if g == "T" or R.SERVICO_TI.search(obj):
        cats.append(ORDEM[14])
    if g == "C" or R.CONSULTORIA.search(obj):
        cats.append(ORDEM[18])
    if g == "E" or R.EAD.search(obj):
        cats.append(ORDEM[20])
    if saas and ORDEM[17] not in cats:
        cats.append(ORDEM[17])
    cats = [c for c in ORDEM if c in set(cats)]
    if not cats:
        return False, "sem palavra-chave nossa", [], [], [], "", 0, 0
    # 3) nota de 0 a 10
    pq, at = [], []
    ws = sorted((peso(c) for c in cats if peso(c)[0]), key=lambda w: (w[0], w[3]), reverse=True)
    base = ws[0][0] if ws else 0
    tem = {w[2] for w in ws}
    extra = [w for w in ws[1:] if w[0] >= 7 and not (w[2] in PAI and PAI[w[2]] in tem)]
    sc = base + min(1.5, 0.75 * len(extra))
    linha = ws[0][1] if ws else ""
    if ws:
        pq.append("linha: " + " + ".join([ws[0][1]] + [w[1] for w in extra]))
    if not v:
        sc += 1
        pq.append("valor sigiloso")
    elif v < 20000:
        sc -= 2
        at.append(f"valor baixo ({brl(v)})")
    elif v < 100000:
        pass
    elif v < 500000:
        sc += 1
    elif v < 2e6:
        sc += 2
    elif v < 1e7:
        sc += 3
    else:
        sc += 3.5
    med = [i for i in its if METRICA.search(n(i[1])) and float(i[0] or 0) > 1]
    if med:
        sc += 1
        pq.append("preço por unidade de medida (" + n(max(med, key=lambda i: float(i[4] or 0))[1])[:20] + ")")
    v_l = sum(float(i[4] or 0) for i in its if LIC_ITEM.search(n(i[2])[:120]) and not material(i))
    pn = (v_m + v_l) / v_t if v_t else pm
    if pn >= 0.10:
        sc -= min(4, pn * 100 / 25)
        at.append(f"{round(pn * 100)}% do valor não é serviço (licença ou material)")
    if saas:
        sc -= 1
        at.append("SaaS (sistema, não serviço puro)")
        v_r = sum(float(i[4] or 0) for i in its if (RAMO_ITEM.search(n(i[2])[:160]) and not LIC_ITEM.search(n(i[2])[:120]))
                  or U_UST.search(n(i[1])) or U_PF.search(n(i[1])) or U_HORA.search(n(i[1])))
        if v_t and v_r / v_t < 0.9:
            sh = round(v_r / v_t * 100)
            sc -= 1 + max(0, 50 - sh) / 15
            at.append(f"só {sh}% do valor é serviço nosso (o resto é licença/plataforma)")
    elif v_l and v_t and v_l / v_t < 0.10:
        sc -= 1.5
        at.append("tem item de licença/locação: confira se é aceitável")
    if (set(cats) & set(DOC + SW)) and NUVEM_LOTE.search(o) and not saas:
        sc -= 1
        at.append("inclui nuvem/hospedagem no lote")
    if "credenciamento" in n(x.get("mod")):
        sc -= 1.5
        at.append("credenciamento")
    fe = x.get("fe") or ""
    hrs = 9999 if fe[:4] >= "2090" else (datetime.datetime.fromisoformat(fe) - agora).total_seconds() / 3600
    if hrs != 9999 and hrs > 24 * 365:
        sc -= 1.5
        at.append("prazo muito longo")
    if hrs < 24:
        sc -= 5 if urgencia else 0
        at.insert(0, "fecha em menos de 24 horas")
    elif hrs < 48:
        sc -= 2 if urgencia else 0
        at.insert(0, "fecha em menos de 2 dias")
    elif hrs < 9999:
        pq.append(f"{int(hrs // 24)} dias para preparar")
    nota = round(max(0, min(10, sc * 10 / 15)), 1)
    return True, "", cats, at, pq, linha, nota, round(sc, 2)


def principais_itens(x, k=3):
    its = sorted([list(i) + [None] * (7 - len(i)) for i in (x.get("it") or [])], key=lambda i: -float(i[4] or 0))
    out = []
    for i in its[:k]:
        q = i[0]
        q = (f"{q:,.0f}" if float(q or 0) == int(float(q or 0)) else f"{q:,.2f}").replace(",", ".") if q else "?"
        un = "sigiloso" if i[6] else brl(i[3])
        tot = "sigiloso" if i[6] else brl(i[4])
        out.append(f"{q} {i[1] or ''} × {un} = {tot} — {' '.join(str(i[2]).split())[:80]}")
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--abertas", help="abertas.json de uma coleta já feita (pula a coleta)")
    p.add_argument("--ufs", help="ex.: MG,SP (padrão: Brasil inteiro)")
    p.add_argument("--threads", type=int, default=6)
    g = p.add_mutually_exclusive_group()
    g.add_argument("--hoje", action="store_true")
    g.add_argument("--amanha", action="store_true")
    g.add_argument("--semana", action="store_true")
    g.add_argument("--ate", help="AAAA-MM-DD: só as que fecham até essa data")
    p.add_argument("--palavra", help="só as que têm essa palavra-chave (ex.: digitalização, UST, fixo mensal)")
    p.add_argument("--min-nota", type=float, default=7.0, help="nota mínima do ranking (padrão 7)")
    p.add_argument("--por-palavra", type=int, default=15, help="quantas mostrar por palavra-chave no melhores.md (padrão 15; 0 = todas)")
    p.add_argument("--sem-conferir", action="store_true", help="não confere no PNCP, na hora, se as aprovadas seguem abertas")
    p.add_argument("--saida")
    a = p.parse_args()
    agora = datetime.datetime.now(BRT).replace(tzinfo=None)
    saida = a.saida or os.path.abspath(f"saida_{agora:%Y-%m-%d_%H%M}")
    os.makedirs(saida, exist_ok=True)
    if a.abertas:
        abertas = json.load(open(a.abertas, encoding="utf-8"))
        fonte = f"coleta reaproveitada ({a.abertas})"
    else:
        ns = argparse.Namespace(saida=os.path.join(saida, "coleta"), dados=os.path.join(saida, "dados"), ufs=a.ufs,
                                threads=a.threads, itens="relevantes")
        pasta = B.cmd_coletar(ns)
        abertas = json.load(open(os.path.join(pasta, "abertas.json"), encoding="utf-8"))
        fonte = "coleta nova no PNCP"
    for x in abertas:  # o link com www abre direto no navegador
        if (x.get("lp") or "").startswith("https://pncp.gov.br/"):
            x["lp"] = "https://www." + x["lp"][len("https://"):]
    if a.ufs:
        ufs = {u.strip().upper() for u in a.ufs.split(",")}
        abertas = [x for x in abertas if x.get("uf") in ufs]
    agora_s = agora.strftime("%Y-%m-%dT%H:%M")
    abertas = [x for x in abertas if (x.get("fe") or "") > agora_s]
    paradas = Counter(x.get("sit") for x in abertas if re.search(r"suspens|revogad|anulad|cancelad|desert|fracassad", n(x.get("sit"))))
    abertas = [x for x in abertas if not re.search(r"suspens|revogad|anulad|cancelad|desert|fracassad", n(x.get("sit")))]
    total = len(abertas)
    hoje = agora.date()
    if a.hoje or a.amanha or a.semana or a.ate:
        if a.hoje:
            lim_ini, lim_fim = hoje, hoje
        elif a.amanha:
            lim_ini = lim_fim = hoje + datetime.timedelta(days=1)
        elif a.semana:
            lim_ini, lim_fim = hoje, hoje + datetime.timedelta(days=7)
        else:
            lim_ini, lim_fim = hoje, datetime.date.fromisoformat(a.ate)
        abertas = [x for x in abertas if lim_ini.isoformat() <= x["fe"][:10] <= lim_fim.isoformat()]
    periodo = bool(a.hoje or a.amanha or a.semana or a.ate)  # quem pediu um período já sabe que fecha logo: não tira nota por isso
    apr, fora = [], []
    for x in abertas:
        ok, mot, cats, at, pq, linha, nota, pts = avaliar(x, agora, urgencia=not periodo)
        if ok:
            apr.append(dict(x, cats=cats, at=at, pq=pq, linha=linha, nota=nota, pts=pts))
        elif mot not in ("fora do ramo", "sem palavra-chave nossa"):
            fora.append(dict(x, motivo=mot))
    vistos, unicas = set(), []
    for x in sorted(apr, key=lambda x: -x["pts"]):  # a mesma licitação publicada duas vezes (dois portais) conta uma vez
        chave = (x.get("cnpj"), n(re.sub(r"^\[[^\]]*\]\s*-?\s*", "", x["obj"]))[:120], x["fe"][:10], round(x.get("v") or 0))
        if chave not in vistos:
            vistos.add(chave)
            unicas.append(x)
    apr = unicas
    conferidas, avisos = 0, []
    if not a.sem_conferir and apr:  # a coleta pode ter horas: confere agora, no PNCP, se cada aprovada segue aberta
        from concurrent.futures import ThreadPoolExecutor

        def situacao(x):
            return B.http(f"{B.PNCP}/api/consulta/v1/orgaos/{x['cnpj']}/compras/{x['ano']}/{x['seq']}", tentativas=4)
        with ThreadPoolExecutor(max(1, min(a.threads, 6))) as ex:
            atual = list(ex.map(situacao, apr))
        seguem = []
        for x, d in zip(apr, atual):
            if not isinstance(d, dict):
                x["at"] = x["at"] + ["situação não conferida agora (PNCP não respondeu)"]
                seguem.append(x)
                continue
            conferidas += 1
            sit = d.get("situacaoCompraNome") or ""
            fe = (d.get("dataEncerramentoProposta") or "")[:16]
            if sit and not re.search(r"divulgada", n(sit)):
                paradas[sit + " (conferido agora)"] += 1
                fora.append(dict(x, motivo=f"{sit} (conferido agora no PNCP)"))
                avisos.append((x, f"está **{sit.lower()}** no PNCP"))
            elif fe and fe <= agora_s:
                fora.append(dict(x, motivo="proposta já encerrada (conferido agora no PNCP)"))
            else:
                if fe and fe != x["fe"][:16]:
                    x["at"] = x["at"] + [f"data mudou para {dt(fe)} (conferido agora)"]
                    x["fe"] = fe
                seguem.append(x)
        if periodo:
            for x in seguem:
                if not lim_ini.isoformat() <= x["fe"][:10] <= lim_fim.isoformat():
                    fora.append(dict(x, motivo=f"data mudou para {dt(x['fe'])}, fora do período (conferido agora no PNCP)"))
                    avisos.append((x, f"**mudou de data para {dt(x['fe'])}**, fora do período pedido"))
            seguem = [x for x in seguem if lim_ini.isoformat() <= x["fe"][:10] <= lim_fim.isoformat()]
        apr = seguem
        print(f"conferidas agora no PNCP: {conferidas} de {len(atual)}", file=sys.stderr)
    if a.palavra:
        alvo = n(a.palavra)
        apr = [x for x in apr if any(alvo in n(c) for c in x["cats"])]
    apr.sort(key=lambda x: (-x["pts"], -(x.get("v") or 0)))
    top = [x for x in apr if x["nota"] >= a.min_nota]
    # ---------------- melhores.md (pronto para o chat)
    L = [f"# Melhores pregões DigitalGov · {agora:%d/%m/%Y %H:%M} (horário de Brasília)", "",
         f"Fonte: API oficial do PNCP, {fonte}. Abertas lidas: {total}. Passaram no filtro rigoroso: {len(apr)}. "
         f"Com nota {str(a.min_nota).replace('.', ',')} ou mais: {len(top)}."
         + (f" Tiradas por estarem suspensas, revogadas ou anuladas: {sum(paradas.values())}." if paradas else "")
         + (f" Situação conferida agora no PNCP: {conferidas}." if conferidas else ""), "",
         f"## 🏆 Mais qualidade (nota {str(a.min_nota).replace('.', ',')} ou mais, de 0 a 10)", ""]
    if avisos:
        L += ["**⚠️ Mudaram agora (conferido no PNCP):**"]
        L += [f"- {x['mun']}/{x['uf']} · {brl_curto(x.get('v'))} · {curto(x['obj'], 80)} · {txt} · [PNCP]({x['lp']})" for x, txt in avisos]
        L.append("")
    for k, x in enumerate(top, 1):
        aviso = (" · ⚠️ " + "; ".join(x["at"])) if x["at"] else ""
        L.append(f"{k}º · **{str(x['nota']).replace('.', ',')}** · {dt(x['fe'])} · {x['mun']}/{x['uf']} · **{brl_curto(x.get('v'))}** · "
                 f"{x['linha']}{aviso} · [PNCP]({x['lp']})")
        L.append(f"   {' '.join(x['obj'].split())[:160]}")
        for i in principais_itens(x):
            L.append(f"   • {i}")
    if not top:
        L.append("Nenhuma licitação aberta chegou à nota mínima.")
    lim = a.por_palavra or 10 ** 6
    L += ["", f"## 🔑 Por palavra-chave (nota 5 ou mais, até {a.por_palavra or 'todas'} por palavra, da maior nota para a menor)", ""]
    for c in ORDEM:
        xs = sorted([x for x in apr if c in x["cats"]], key=lambda x: (-x["pts"], -(x.get("v") or 0)))
        boas = [x for x in xs if x["nota"] >= 5]
        soma = sum(x.get("v") or 0 for x in xs)
        L.append(f"**{c} · {len(xs)} aprovadas**" + (f" · {brl_curto(soma)}" if soma else ""))
        if not xs:
            L.append("- nenhuma licitação aberta com essa palavra")
        elif not boas:
            L.append("- nenhuma com nota 5 ou mais (todas estão no aprovadas.csv)")
        resto = len(xs) - min(len(boas), lim)
        for x in boas[:lim]:
            L.append(f"- {dt(x['fe'])} · {x['mun']}/{x['uf']} · **{brl_curto(x.get('v'))}** · nota {str(x['nota']).replace('.', ',')}"
                     f"{' ☁️' if 'SaaS' in ' '.join(x['at']) else ''} · {curto(x['obj'], 90)} · [PNCP]({x['lp']})")
        if xs and resto:
            L.append(f"- mais {resto} no aprovadas.csv")
        L.append("")
    L.append("☁️ = SaaS (sistema). Valores e datas do PNCP; confira sempre o edital antes de disputar.")
    open(os.path.join(saida, "melhores.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    # ---------------- CSVs e JSON
    cab = ["posição", "nota", "data e hora", "município", "UF", "órgão", "modalidade", "valor", "linha principal", "palavras-chave",
           "por que é boa", "atenção", "objeto", "principais itens", "link PNCP", "link do portal"]
    with open(os.path.join(saida, "aprovadas.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(cab)
        for k, x in enumerate(apr, 1):
            w.writerow([k, str(x["nota"]).replace(".", ","), dt(x["fe"]), x["mun"], x["uf"], x["org"], x["mod"], brl(x.get("v")), x["linha"],
                        " | ".join(x["cats"]), "; ".join(x["pq"]), "; ".join(x["at"]), x["obj"], " | ".join(principais_itens(x)), x["lp"],
                        x.get("ld") or "não informado"])
    with open(os.path.join(saida, "fora.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["motivo", "data e hora", "município", "UF", "valor", "objeto", "link PNCP"])
        for x in sorted(fora, key=lambda x: x["motivo"]):
            w.writerow([x["motivo"], dt(x["fe"]), x["mun"], x["uf"], brl(x.get("v")), x["obj"], x["lp"]])
    campos = ("id", "fe", "mun", "uf", "org", "mod", "v", "obj", "lp", "ld", "cats", "at", "pq", "linha", "nota")
    json.dump(dict(gerado=agora.isoformat(timespec="minutes"), abertas_lidas=total, aprovadas=[{c: x.get(c) for c in campos} for x in apr],
                   fora=Counter(x["motivo"].split(" (")[0] for x in fora).most_common()),
              open(os.path.join(saida, "resultado.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"abertas lidas {total} | aprovadas {len(apr)} | nota >= {a.min_nota}: {len(top)}")
    print("saíram no filtro:", dict(Counter(x["motivo"].split(" (")[0] for x in fora).most_common(8)))
    print(f"OK {saida}/melhores.md")


if __name__ == "__main__":
    main()
