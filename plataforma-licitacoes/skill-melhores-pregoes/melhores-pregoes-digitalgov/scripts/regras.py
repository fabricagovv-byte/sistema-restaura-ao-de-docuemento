"""Regras da busca: palavras-chave, grupos, exclusões e métricas.

Tudo aqui trabalha sobre texto NORMALIZADO (sem acento, minúsculo), feito por `norm()`.
Para mudar o que a busca encontra, edite só este arquivo.
"""
import re
import unicodedata


def norm(t):
    """'Gestão Documental' -> 'gestao documental' (sem acento, minúsculo)."""
    return unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()


def norm_mesmo_tamanho(t):
    """Igual a norm(), mas preserva o tamanho do texto (1 caractere -> 1 caractere).
    Serve para achar o trecho no texto normalizado e recortar do texto original."""
    return "".join((unicodedata.normalize("NFKD", c)[:1] or " ").lower()[:1] or " " for c in t)


# ---------------------------------------------------------------------------
# 1) PALAVRAS-CHAVE (rótulo mostrado no painel)  — buscadas no objeto da licitação
# ---------------------------------------------------------------------------
PALAVRAS = [
    (r"digitaliza", "DIGITALIZAÇÃO"),
    (r"indexa|\bocr\b", "INDEXAÇÃO"),
    (r"gestao documental|gestao de documentos|arquivistic|organizacao (de|do) acervo|tratamento (tecnico|documental|de acervo)", "GESTÃO DOCUMENTAL"),
    (r"\bged\b|gerenciamento eletronico de documentos|gestao eletronica de documentos", "GED"),
    (r"\bust\b|unidades? de servico tecnico", "UST"),
    (r"pontos? de funcao", "PONTO DE FUNÇÃO"),
    (r"\bsprints?\b", "SPRINT"),
    (r"fixo mensal|valor fixo", "FIXO MENSAL"),
    (r"horas? tecnica|hora de servico tecnico|horas de servicos? tecnicos?", "HORAS TÉCNICAS"),
    (r"fabrica de software|desenvolvimento de (novo )?software|desenvolvimento,? (e )?manutencao|implementacao agil", "FÁBRICA DE SOFTWARE"),
    (r"sustentacao", "SUSTENTAÇÃO"),
    (r"service desk|help ?desk|central de servicos", "SERVICE DESK"),
    (r"(software|sistema(?! unico)|prontuario eletronico)[^.;]{0,60}saude|saude[^.;]{0,60}(software|plataforma|prontuario eletronico|sistema (de gestao|informatizado))|e-sus", "SOFTWARE DE SAÚDE"),
    (r"\bead\b|educacao a distancia|ensino a distancia|e-learning|cursos? (on-?line|a distancia)|ambiente virtual de aprendizag|bncc computacao", "EAD"),
    (r"pesquisa de (satisfacao|campo|opiniao)", "PESQUISA"),
    (r"consultori[^.;]{0,60}(tecnologia|\btic\b|\bti\b|informatica|lgpd|dados)|(tecnologia|\btic\b|informatica)[^.;]{0,30}consultori", "CONSULTORIA TIC"),
    (r"tecnologia da informacao|\btic\b|informatica|nuvem|data ?center|infraestrutura de ti|seguranca da informacao|backup|hospedagem", "TIC"),
]

# Métricas de cobrança procuradas no objeto, na unidade e na descrição dos itens
METRICAS = [
    (r"\bust\b|unidades? de servico tecnico|\bund\.? servico tecnico", "UST"),  # "UND SERVIÇO TÉCNICO" = unidade do catálogo
    (r"pontos? de funcao|\bpf\b", "PF"),
    (r"\bsprints?\b", "SPRINT"),
    (r"fixo mensal|valor fixo mensal", "FIXO MENSAL"),
    (r"horas? (de servicos? )?tecnic|\bhst\b|banco de horas", "HORAS TÉCNICAS"),
]

# Item cadastrado como "material" no PNCP mas que descreve serviço (muitos órgãos marcam errado)
ITEM_SERVICO = re.compile(r"servic|prestacao|manutencao|suporte|hospedagem|implantacao|treinamento|capacitacao|consultori|assessoria|"
                          r"desenvolvimento|digitaliza|indexa|\bhoras?\b|mensal|\bmes(es)?\b|curso|sustentacao|operacao|monitoramento|\bust\b|ponto de funcao")

# Unidade de item que indica cobrança por mês
UNID_MENSAL = re.compile(r"\bm[eê]s\b|meses|mensal|/m[eê]s", re.I)


def PERFIL_MENSAL(item):
    """Item 'PERFIL PROFISSIONAL' cobrado por mês (ex.: '1 perfil x 12 meses', 'valor mensal')."""
    return bool(re.search(r"perfil profissional", norm(item[1])) and re.search(r"mensal|meses", norm(item[2])))

# ---------------------------------------------------------------------------
# 2) FORA DO NOSSO RAMO — descarta antes de classificar
# ---------------------------------------------------------------------------
NAO_E_NOSSO = re.compile(
    r"sistemas? (de )?(abastecimento|esgot|drenag|ilumina|som\b|sonoriza|energia|fotovolt|solar|climatiza|ar[- ]condicionado|"
    r"combate|alarme|irriga|captacao|bombeamento|aquecimento|freio|arquivo deslizante|hidraul|eletric|exaust|refrigera|gases|"
    r"tratamento de agua|prevencao)|medicament|odontolog|hospitalar|exames?\b|laborato|veicul|pneu|(?<!mao de )(?<!mao-de-)obras?\b|pavimenta|"
    r"construcao|reforma|alimenti|merenda|uniforme|mobiliario|combustiv|credenciamento de (medic|pessoas fisicas|clinic|"
    r"prestadores de servicos de saude)|leilao|alienacao|imovel|cesta|vale[- ]alimentacao|passagens aereas|"
    r"agenciamento de viage|transporte (escolar|de passageiros|de cargas)|limpeza|vigilancia patrimonial|portaria(?!\s+(sgd|mgi|gm|ms|n\b|no\b|n\d|\d|interministerial|conjunta|normativa))|jardinag|"
    r"dedetiza|lavanderia|brinquedo|esportiv|instrumentos musicais|protese|ortese|fisioterap|microfilm|servicos de saude|"
    r"consultas (medicas|oftalmolog|especializadas)|cirurgi|oftalmolog|sistema unico de saude|(?<!e-)\bsus\b|vitimas|acolhimento|"
    r"iluminacao publica|rede de energia|estrutura metalica|\bviga\b|seguros? (de|para) (responsabilidade|vida|veicul|frota|predial|patrimon)|"
    r"turismo|agente de integracao|estagi|clipping|hotelaria|borracharia|toldos?\b|glicose|equipamentos? medic|mamograf|obras? de arte|"
    r"regularizacao fundiaria|cadastr(o|al) imobiliari|diagnostico laborat|point.of.care|decoracao|ornamentacao"
)
# Palavras fortes que mantêm a licitação mesmo se NAO_E_NOSSO casar (ex.: "digitalização de prontuários")
FORTES = re.compile(r"digitaliz|gestao documental|\bged\b|indexa|\bust\b|pontos? de funcao|\bsprint|fabrica de software|sustentacao de (sistema|software)|software|sistema de gestao")

# ---------------------------------------------------------------------------
# 3) GRUPOS  (a ordem dos testes importa)
# ---------------------------------------------------------------------------
GRUPOS = {
    "D": "📄 Digitalização / gestão documental",
    "M": "🧮 Software (fábrica, sustentação, UST/PF/Sprint)",
    "E": "🎓 EAD / capacitação",
    "C": "🧭 Consultoria TIC",
    "T": "🛠️ Serviços de TI",
    "K": "🔑 Outras palavras-chave",
    "L": "🖥️ Licença / locação de sistema",
    "Q": "💻 Equipamentos de TI",
    "F": "📡 Internet / telefonia",
    "P": "🖨️ Impressão",
}
GRUPOS_SERVICO = "DMECTK"
# Palavras que, sozinhas, colocam a licitação no grupo K (métricas soltas e "TIC" genérico não bastam)
PALAVRAS_K = {"DIGITALIZAÇÃO", "INDEXAÇÃO", "GESTÃO DOCUMENTAL", "GED", "UST", "PONTO DE FUNÇÃO", "SPRINT", "FÁBRICA DE SOFTWARE",
              "SUSTENTAÇÃO", "SERVICE DESK", "SOFTWARE DE SAÚDE", "EAD", "PESQUISA", "CONSULTORIA TIC"}  # os que podem virar ⭐ (serviço). L, Q, F e P nunca viram ⭐.

IMPRESSAO = re.compile(r"outsourcing de impress|impressao corporativa|(locacao|outsourcing)[^.;]{0,40}(multifuncion|impressora|copiadora)|copia, impressao|locacao de (impressoras|multifuncion|equipamentos de impressao|maquinas copiadoras)|servicos? (continuados? )?de impressao|reprografia")
TELECOM = re.compile(r"telefonia|\bstfc\b|\bsmp\b|comunicacoes unificadas|\bucaas\b|acesso (dedicado |movel )?a internet|conectividade|\binternet\b|links? (dedicad|de dados|de internet|de comunica)|fibras? opticas?|infovia|\bvoip\b|\bpabx\b|sip trunk|\bmpls\b|sd-?wan|banda larga|telecomunica|chips? de dados")
EQUIPAMENTO = re.compile(
    r"certificad[oa]s? digita|e-?cpf|e-?cnpj|locacao de (equipamentos|computador|notebook|desktop|microcomputador|nobreak|tablet|servidor)|"
    r"(aquisicao|fornecimento|compra)[^.;]{0,90}(computador|notebook|desktop|microcomputador|\bservidor|servidores|storage|switch|roteador|"
    r"nobreak|tablet|monitores|impressora|equipamentos? (de )?(informatica|tecnologia|ti\b|rede)|materia(l|is) de informatica|perifericos|"
    r"scanner|access point|firewall|appliance|toner|cartucho)|"
    r"(aquisicao|fornecimento|compra)[^.;]{0,60}materia(l|is)[^.;]{0,30}(\btic\b|\bti\b|informatica|tecnologia)"
)
LICENCA = re.compile(
    r"(plataforma|solucao|sistema)[^.;]{0,40}gestao publica|gestao publica (municipal|integrada)|disponibilizacao[^.;]{0,30}(sistema|solucao|plataforma|software)|licenca|licenciamento|subscri|\bsaas\b|software como servico|locacao (mensal )?de (sistema|software|solucao|programa)|"
    r"cessao (temporaria )?de (uso|direito)|sistemas? (integrado|informatizado)s? de gestao|sistema de gestao (publica|municipal|"
    r"tributaria|da saude|de saude|escolar|educacional|hospitalar)|software de gestao|\berp\b|direito de uso"
)
DOCUMENTAL = re.compile(r"arquivolog|preservacao digital|armazenamento qualificado|digitaliz|gestao documental|gestao de documentos|\bged\b|indexacao|arquivistic|tratamento (tecnico|documental|de acervo)|organizacao (de|do) acervo|guarda (externa )?de documentos")
# Licença/locação "forte": vence documental e software (salvo métrica de fábrica)
LICENCA_FORTE = re.compile(r"licenca|licenciamento|subscri|\bsaas\b|software como servico|locacao[^.;]{0,70}(sistema|software|solucao)|cessao (temporaria )?de (uso|direito)|direito de uso|assinatura (de|anual)|google workspace|microsoft 365|office 365")
# Software sob medida "forte": métrica ou fábrica — vence a regra de licença
SOFTWARE_FORTE = re.compile(r"fabrica de software|desenvolvimento[^.;]{0,40}(sistema|software|aplicativ|aplicacao)|\bust\b|unidades? de servico tecnico|pontos? de funcao|\bsprint|implementacao agil")
SOFTWARE = re.compile(r"desenvolvimento[^.;]{0,40}(sistema|software|aplicativ|aplicacao|portal|site|solucao|plataforma)|desenvolvimento[^.;]{0,90}\bsoftware|ciclo de vida (de|do|dos) (software|sistema)|(testes|qualidade) de software|perfis? profissiona(l|is) (alocados?|de ti\b)|fabrica de software|sustentacao (de|dos|do) (sistema|software|aplica|solucao|ecossistema)|manutencao (evolutiva|corretiva|adaptativa)[^.;]{0,40}(sistema|software|aplica)|\bust\b|unidades? de servico tecnico|pontos? de funcao|\bsprint|implementacao agil")
EAD = re.compile(r"conteudos? (educacionais )?digitais|materiais didaticos digitais|objetos de aprendizagem|\bead\b|educacao a distancia|ensino a distancia|e-learning|cursos? (on-?line|a distancia)|ambiente virtual de aprendizag|habilidades digitais|bncc computacao|pensamento computacional|educacao digital")
CONSULTORIA = re.compile(r"consultori[^.;]{0,60}(tecnologia|\btic\b|\bti\b|informatica|banco de dados|lgpd|migracao|dados)|(tecnologia|\btic\b|informatica)[^.;]{0,30}consultori|\blgpd\b")
SERVICO_TI = re.compile(
    r"suporte tecnico[^.;]{0,40}(ti\b|tic\b|informatica|tecnologia|sistema|rede|usuario|software|hardware|equipamento|servidor)|"
    r"manutencao (preventiva|corretiva|preventiva e corretiva)[^.;]{0,40}(computador|equipamentos de (informatica|ti|tecnologia)|rede|servidor|"
    r"microcomputador|informatica|ativos de rede|data ?center|hardware)|service desk|help ?desk|central de (servicos|atendimento) de ti|"
    r"infraestrutura (de|da) (ti\b|tic\b|rede|tecnologia|informatica)|cabeamento (estruturado|logico)|rede (logica|estruturada)|redes de computadores|"
    r"seguranca da informacao|ciberseg|seguranca cibernetica|teste de (intrusao|invasao)|pentest|\bsoc\b|nuvem|\bcloud\b|\biaas\b|"
    r"hospedagem[^.;]{0,80}(site|sistema|dados|aplica|servidor|portal|website|banco|e-?mail)|servicos de (ti|tic)\b|"
    r"(suporte|manutencao)[^.;]{0,20}(em|de) informatica|servicos (tecnicos )?(especializados )?de informatica|"
    r"data ?center|colocation|backup|"
    r"banco de dados|business intelligence|inteligencia artificial|ciencia de dados|analise de (dados|informac)|mainframe|"
    r"tecnologia da informacao|servicos de informatica|\btic\b"
)

# Exclusões finais da lista ⭐ (mesmo sendo serviço): coisas que não são da nossa linha
NAO_ESTRELA = re.compile(
    r"\bkits?\b|material didatico|materiais didaticos|livros|apostila|certificados? digita|whatsapp|\bsms\b|videomonitor|cftv|"
    r"recadastramento|planta generica|gestao hospitalar|bem-estar|totem|leiloeir|empresti|consignad|seguros? (de vida|veicular|predial|patrimonial)|"
    r"corretora de seguros|telemedicina|microfilm|agente de integracao|estagi"
)


# Palavras genéricas: se o objeto só tem isso ("Serviços de TI", "Serviços comuns"), olhamos também os itens
GENERICAS = set("""contratacao contratar empresa especializada especializado prestacao servico servicos de da do das dos e para em
no na a o registro precos preco futura eventual comuns ti tic informatica tecnologia informacao conforme edital termo referencia
objeto aquisicao pessoa juridica tecnicos tecnico especializados continuados continuo""".split())


def objeto_generico(obj_norm):
    return not [w for w in re.findall(r"[a-z]+", obj_norm) if w not in GENERICAS]


MANUT_SW = re.compile(r"manutenc(ao|oes)[^.;]{0,40}(adaptativa|perfectiva|evolutiva)[^.;]{0,160}(sistema|software|aplica|\berp\b|modulos|plataforma|portal)|sustentacao (tecnica )?(de|dos|do|da) (modulos|sistemas?|software|aplica|erp)")
SEM_ALUGUEL = re.compile(r"locacao|licenc|cessao|subscri|saas|software como servico|assinatura|direito de uso|disponibilizacao de (sistema|software|solucao)|fornecimento de (sistema|software|solucao)|softwares? de gestao")

def grupo(obj_norm):
    """Devolve a letra do grupo ou None (fora do ramo). obj_norm = norm(objeto)."""
    o = re.sub(r"^\[[^\]]*\]\s*-?\s*", "", obj_norm)  # tira prefixos tipo "[Portal de Compras Públicas] - "
    if NAO_E_NOSSO.search(o) and not FORTES.search(o):
        return None
    if IMPRESSAO.search(o):
        return "P"
    eq = EQUIPAMENTO.search(o)
    if eq and "servic" not in eq.group(0) and not (SOFTWARE.search(o) or DOCUMENTAL.search(o) or re.search(r"nuvem|iaas|hospedad", o)):
        return "Q"
    if TELECOM.search(o) and not (SOFTWARE_FORTE.search(o) or DOCUMENTAL.search(o)):
        return "F"
    if LICENCA_FORTE.search(o) and not SOFTWARE_FORTE.search(o) and not re.search(r"digitalizacao (de|do|dos)", o):
        return "L"
    if DOCUMENTAL.search(o):
        return "D"
    if SOFTWARE_FORTE.search(o):
        return "M"
    # manutenção/sustentação de sistema já implantado (ex.: "manutenção corretiva, adaptativa e evolutiva do ERP")
    # é serviço de software, desde que não venha junto com locação, licença ou assinatura do sistema
    if MANUT_SW.search(o) and not SEM_ALUGUEL.search(o):
        return "M"
    if LICENCA.search(o):
        return "L"
    if SOFTWARE.search(o):
        return "M"
    if EAD.search(o):
        return "E"
    if CONSULTORIA.search(o):
        return "C"
    if SERVICO_TI.search(o):
        return "T"
    return None


# ---------------------------------------------------------------------------
# 4) FICHA DO EDITAL — assuntos procurados no texto dos documentos
# ---------------------------------------------------------------------------
ASSUNTOS = [
    ("sessao", "Sessão e envio de propostas", r"sessao publica|abertura da sessao|data da sessao|envio (das|de) propostas|recebimento das propostas|horario de brasilia"),
    ("impug", "Impugnação e esclarecimentos", r"impugna|pedidos? de esclarecimento"),
    ("crit", "Critério de julgamento e disputa", r"criterio de julgamento|menor preco (global|por item|por lote|por grupo)|maior desconto|modo de disputa|aberto e fechado"),
    ("me", "ME/EPP e participação", r"exclusiv\w* (para|a|as|de) (me|microempresas?)|cota reservada|lei complementar n?o? ?123|consorcio"),
    ("vig", "Vigência e prazos", r"vigencia (do contrato|contratual|sera|de \d)|prazo de vigencia|prazo de (execucao|inicio|implantacao|entrega|prestacao)"),
    ("tec", "Qualificação técnica (atestados)", r"atestados? de capacidade|capacidade tecnic|qualificacao tecnic|quantitativo minimo|parcela de maior relevancia|registro (no|junto ao|na) (crea|cra|conselho)"),
    ("eco", "Qualificação econômico-financeira", r"patrimonio liquido|capital social minimo|capital circulante|indices? de liquidez|liquidez geral|solvencia geral|balanco patrimonial"),
    ("gar", "Garantia", r"garantia (contratual|de execucao|da proposta|da contratacao|do contrato)|seguro.garantia"),
    ("vis", "Visita técnica / vistoria", r"visita tecnica|vistoria"),
    ("poc", "Prova de conceito / amostra", r"prova de conceito|\bamostras?\b"),
    ("eq", "Equipe e profissionais", r"equipe tecnica|equipe minima|responsavel tecnico|preposto|dedicacao exclusiva|postos? de (trabalho|servico)"),
    ("sla", "Níveis de serviço (IMR/SLA)", r"instrumento de medicao|\bimr\b|acordo de nivel|niveis? minimos? de servico|\bsla\b"),
    ("pag", "Pagamento", r"pagamento (sera|devera|ocorrera|efetuado)|prazo (para|de) pagamento"),
    ("prop", "Proposta: validade e planilhas", r"validade da proposta|prazo de validade (da|das) propostas?|planilha de (custos|formacao)"),
    ("loc", "Local de execução / escritório", r"local (de|da) (execucao|prestacao)|instalacao de escritorio|escritorio (no|na|em)"),
    ("sub", "Subcontratação", r"subcontrata"),
]
