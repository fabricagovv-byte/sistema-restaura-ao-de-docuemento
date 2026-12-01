"""Categorias do relatório 'Licitações Abertas' (modelo DigitalGov): regras pelo objeto e pelos itens.
Ordem = prioridade (uma licitação fica na primeira que casar)."""
import re
import unicodedata

nm = lambda s: " ".join(re.sub(r"[^a-z0-9 ]", " ", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()).split())  # noqa: E731

DOC = r"digitaliza|indexa|gestao documental|gestao arquivistica|\bged\b|\becm\b|microfilm|guarda (externa )?de (documentos|acervo|arquivos?)|tratamento (documental|arquivistico|de acervo)|organizacao de (acervo|arquivo|documentos)|escaneamento|higienizacao de documentos|custodia de documentos|arquivo (fisico|morto|permanente|intermediario)|acervo (documental|arquivistico)|gestao eletronica de (documentos|processos)|desmaterializa|gerenciamento eletronico de documentos"
DOC_FORA = r"radiolog|raio x|mamogra|imagens? (medica|radiolog)|tv digital|certificado digital|placa de video|impressao|reprografia|reproducao de documentos|copias?\b|scanners? de mesa|prateleiras|material(is)? de expediente|equipamentos (de informatica|hospitalares)|locacao de equipamentos|audiovisual|suprimentos|aquisicao|fornecimento de (desktop|scanners?|materiais|\d)|inventario fisico|avaliacao patrimonial|captacao de recursos|processos judiciais|\bcr\b.{0,20}(radiolog|imagem)|sistema de digitalizacao (de imagens|radiogr)|indexacao (de |da |do )?(revista|periodico|artigo)|locacao de .{0,40}(scanners?|equipamentos? de digitaliza)|revistas?\b|periodicos? cientific|base de dados bibliograf"
UST = r"\bust\b|\busts\b|unidades? de servicos? tecnicos?|pontos? de funcao|\bapf\b"
DEV = r"fabrica de software|desenvolvimento (e (manutencao|sustentacao) )?(de |do |dos )?(novos? )?(software|sistemas?|aplicativos?|aplicacoes|solucoes (tecnologica|digita)|portais?|plataforma)|\bsprints?\b|pontos? de historia|metodologia agil|desenvolvimento agil|\bsquads?\b|devops|testes? de software"
SUS = (r"(manutencao|suporte tecnico|atualizacao|atualizacoes)[^.;]{0,60}(sistemas? (de |para )?(informac|informatiz|gestao|web|integrad|eletronic|corporativ)|softwares?|aplicativ|aplicacoes|solucao (tecnologica|de software))|sustentacao (de |dos |do )?(sistemas|software|aplicac|solucoes|ambientes? tecnologic)|manutencao (evolutiva|corretiva|adaptativa|perfectiva|preventiva e corretiva|corretiva e evolutiva|corretiva preventiva e evolutiva)[^.;]{0,40}(sistemas?|software|aplicac|solucao)"
       r"|(suporte tecnico|manutencao)[^.;]{0,30}(de |do |dos |ao |aos )(sistemas?|softwares?|aplicac)|evolucao (de |dos )?sistemas")
# TIC só como serviço técnico (fora: link, internet, nuvem, datacenter, rede, telefonia, licenças, equipamentos)
TIC = (r"service desk|help ?desk|central de servicos|suporte tecnico (de|em|a|aos) (ti|informatica|usuarios|tecnologia)|atendimento (ao usuario|de suporte)|outsourcing de ti"
       r"|servicos? (tecnicos? )?(especializados? )?(de|em) (ti|tecnologia da informacao)|servicos? (continuados|gerenciados) de (ti|tecnologia)|business intelligence|ciencia de dados|analise de dados|engenharia de dados"
       r"|governanca de (ti|dados)|seguranca da informacao|\bsoc\b|alocacao de profissionais de (ti|tecnologia)")
TIC_FORA = (r"links?\b|internet|conectividade|nuvem|cloud|data ?center|datacenter|hospedagem|colocation|rede (logica|de dados|corporativa)|cabeamento|telefonia|fibra|wi ?fi|hiperconverg|backup|armazenamento|storage"
            r"|licen|subscri|assinatura|aquisicao|firewall|antivirus|equipamento|radio|videomonitoramento|seguranca eletronica|impress")
# sistema pronto (licença, locação, SaaS): fica fora, a não ser que o objeto peça desenvolvimento/sustentação de verdade
PRONTO = (r"locacao|licenciamento|licencas? de uso|licenca\b|cessao (de )?(direito )?de uso|subscricao|assinatura|software como servico|\bsaas\b|provimento de (sistema|software|solucao)|fornecimento de (sistema|software|solucao)")
PRONTO_OK = r"sustentacao|manutencao evolutiva|evolutiva|desenvolvimento de (software|sistemas|novas funcionalidades)|fabrica de software"
FORA = (r"aquisicao de (computador|notebook|equipamento|microcomputador|impressora|toner|cartucho|nobreak|switch|servidor|tablet|monitor)|material de informatica|equipamentos de informatica|radiolog|raio x|odontolog|veicul|combustivel|merenda|aliment"
        r"|\bobras?\b|pavimenta|reforma|medicament|uniforme|cftv|cameras?|alarme|motobomba|eventos|outsourcing de impressao|impressao|telefonia movel|aparelhos|mobiliario"
        r"|ar condicionado|climatiza|refrigera|elevador|gerador|incendio|hidraulic|eletric|predial|bombas?\b|nobreak|notebook|computador|laptop|desktop|microcomputador|switch|servidores? de rede|tablets?\b"
        r"|equipamentos|acessorios|insumos|materiais|material\b|microsoft|windows|office 365|antivirus|adobe|autodesk|oracle|vmware|kaspersky|fortinet|google workspace|red hat|veeam|uso perpetuo|certificado digital|acervo bibliografico|livros|aquisicao de .{0,25}servidores")
SOFT = re.compile(r"business intelligence|inteligencia artificial|devops|sistemas? de inteligencia|ciencia de dados|software|sistemas? (de |para )?(informac|informatiz|gestao|web|integrad|eletronico|corporativ|legad)|sistemas? de gestao|aplicativ|plataforma (digital|web|integrada|tecnologica|de gestao)|solucao (tecnologica|integrada de gestao|de software|web)|\berp\b|\bsaas\b|portal (web|institucional|da transparencia)|tecnologia da informacao")
CATS = [("doc", "Digitalização e GED", "#1BA4E0", "#DDF1FB"), ("ust", "UST e ponto de função", "#F7941D", "#FEEFD9"),
        ("dev", "Desenvolvimento · sprint e fábrica", "#E91E78", "#FCE4F0"), ("sus", "Manutenção e sustentação de sistemas", "#8E44AD", "#F1E4F8"),
        ("tic", "Serviços técnicos de TI", "#E53935", "#FDE5E4"), ("mensal", "Fixo mensal de TI", "#0E9F6E", "#E3F6EE")]
RX = {"doc": re.compile(DOC), "ust": re.compile(UST), "dev": re.compile(DEV), "sus": re.compile(SUS), "tic": re.compile(TIC)}
RX_DOC_FORA, RX_FORA = re.compile(DOC_FORA), re.compile(FORA)
# para as que a busca profunda já confirmou como gestão documental: só tira o que claramente não é serviço de digitalização
RX_DOC_FORA_FORTE = re.compile(r"locacao de (equipamentos|.{0,40}scanners?)|scanners? de mesa|fornecimento de \d+ .{0,20}scanners?|inventario fisico|avaliacao patrimonial|audiovisual|indexacao (de |da |do )?(revista|periodico)|acompanhamento de processos judiciais")
RX_TIC_FORA, RX_PRONTO, RX_PRONTO_OK = re.compile(TIC_FORA), re.compile(PRONTO), re.compile(PRONTO_OK)
RX_SPRINT = re.compile(r"\bsprints?\b|pontos? de historia|story points?|\bscrum\b|\bsquads?\b|metodologia agil|desenvolvimento agil|metodos ageis")
METRICAS = [("Sprint", RX_SPRINT), ("UST", re.compile(r"\bust\b|\busts\b|unidades? de servicos? tecnicos?")), ("PF", re.compile(r"pontos? de funcao|\bapf\b")),
            ("Horas", re.compile(r"\bhst\b|horas? (de )?(servicos? )?tecnic|banco de horas|homem ?hora"))]


def metricas(objeto, itens_txt=""):
    t = nm(objeto) + " " + nm(itens_txt)
    return [n for n, rx in METRICAS if rx.search(t)]


def categoria(objeto, itens_txt=""):
    o = nm(objeto); t = nm(itens_txt)
    if RX["doc"].search(o) and not RX_DOC_FORA.search(o):
        return "doc"
    if RX["ust"].search(o) or RX["ust"].search(t):
        return "ust"
    if RX_FORA.search(o):
        return None
    pronto = RX_PRONTO.search(o) and not RX_PRONTO_OK.search(o)
    if RX_SPRINT.search(o) or RX_SPRINT.search(t):  # sprint / ágil no objeto ou nos itens
        return "dev"
    if RX["dev"].search(o) and SOFT.search(o) and not pronto and not re.search(r"licencas? de uso d[ae] ferramenta|aquisicao de licencas|contratacao de \d+ .{0,20}licencas", o):
        return "dev"
    if RX["sus"].search(o) and SOFT.search(o) and not re.search(r"atualizacao (da|de) licenca|registrador eletronico|relogio de ponto|ponto eletronico|whatsapp|renovacao (de|do|da) (suporte|subscric)|subscricao (de|do) suporte|direito de atualizacao|hardware|engenharia|perpetuas|concessao|instituicoes financeiras|estacionamento|videomonitoramento|fotovolt|energia|agua|esgoto|drenagem|arquivo deslizante|abastecimento|freio|pneumatic|luminar|tubos|cloro", o):
        return "sus"
    if RX["tic"].search(o) and not RX_TIC_FORA.search(o) and not pronto:
        return "tic"
    return None


AMPLO = re.compile(r"tecnologia da informacao|\btic?\b|software|sistemas? (de |para )?(informac|informatiz|gestao|web|integrad|eletronic|corporativ)|aplicativ|plataforma (digital|web|tecnologica|integrada)|solucao (tecnologica|integrada de|de ti)|nuvem|data ?center|servicos? de informatica")


def candidata(objeto):
    """Pré-filtro largo: entra para ler os itens (UST/PF costumam aparecer só neles); a decisão final é categoria(objeto, itens)."""
    o = nm(objeto)
    return bool(categoria(objeto) or (AMPLO.search(o) and not re.search(r"aquisicao de (computador|notebook|equipamento|microcomputador|impressora|toner|cartucho|nobreak)|veicul|combustivel|merenda|aliment|\bobras?\b|pavimenta|medicament", o)))


UN_MES = re.compile(r"^(mes|meses|mensal|mensalidade|m e s)\b|\bmes\b|\bmeses\b|mensal")
NUVEM_INFRA = re.compile(r"nuvem|cloud|hospedagem|data ?center|datacenter|\biaas\b|\bpaas\b|colocation|hiperconverg|backup|armazenamento|storage")
TI_ITEM = re.compile(r"software|sistema|licen|locacao|suporte|manutencao|aplicativ|plataforma|modulo|solucao|tecnolog|informatic|portal|\berp\b|\bsaas\b|implantacao|treinamento|helpdesk|service desk")


def fixo_mensal(objeto, itens):
    """Itens cobrados por mês em contrato de TI. Devolve (valor_por_mes, meses, itens_mensais) ou None.
    Fora: infraestrutura de nuvem (hospedagem, datacenter, IaaS/PaaS) quando é a maior parte; manutenção que não é de software."""
    o = nm(objeto)
    if RX_FORA.search(o) and not RX_PRONTO.search(o):
        return None
    if not (SOFT.search(o) or AMPLO.search(o) or RX_PRONTO.search(o)):
        return None
    if re.search(r"telefonia|ramais|pabx|engenharia|relogios? de ponto|registrador(es)? eletronico|ponto eletronico|cuidado assistido|teleatendimento|telemonitoramento|teleassistencia|ambulanc|veicul|rastreamento|videomonitoramento|cameras?|impressora|outsourcing de impressao|link|internet|radio|sonoriza|energia|combustivel|pedagio", o):
        return None
    mens = [i for i in itens if UN_MES.search(nm(i.get("unidadeMedida"))) and TI_ITEM.search(nm(f"{i.get('descricao') or ''} {objeto}"))]
    if not mens:
        return None
    tot = sum((i.get("valorTotal") or 0) for i in mens); nuv = sum((i.get("valorTotal") or 0) for i in mens if NUVEM_INFRA.search(nm(i.get("descricao"))))
    if NUVEM_INFRA.search(o) and not RX_PRONTO.search(o) or (tot and nuv / tot > 0.5):
        return None
    por_mes = sum((i.get("valorUnitarioEstimado") or 0) for i in mens if not i.get("orcamentoSigiloso"))
    meses = max((i.get("quantidade") or 0) for i in mens)
    meses = meses if 1 <= meses <= 120 else 0  # quantidade que não é número de meses (ex.: 500 unidades/mês)
    return por_mes, meses, mens
