"""Categorias do relatório 'Licitações Abertas' (modelo DigitalGov): regras pelo objeto e pelos itens.
Ordem = prioridade (uma licitação fica na primeira que casar)."""
import re
import unicodedata

nm = lambda s: " ".join(re.sub(r"[^a-z0-9 ]", " ", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()).split())  # noqa: E731

DOC = r"digitaliza|indexa|gestao documental|gestao arquivistica|\bged\b|\becm\b|microfilm|guarda (externa )?de (documentos|acervo|arquivos?)|tratamento (documental|arquivistico|de acervo)|organizacao de (acervo|arquivo|documentos)|escaneamento|higienizacao de documentos|custodia de documentos|arquivo (fisico|morto|permanente|intermediario)|acervo (documental|arquivistico)|gestao eletronica de (documentos|processos)|desmaterializa|gerenciamento eletronico de documentos"
DOC_FORA = r"radiolog|raio x|mamogra|imagens? (medica|radiolog)|tv digital|certificado digital|placa de video|impressao|reprografia|reproducao de documentos|copias?\b|scanners? de mesa|prateleiras|material(is)? de expediente|equipamentos (de informatica|hospitalares)|locacao de equipamentos|audiovisual|suprimentos|aquisicao|fornecimento de (desktop|scanners?|materiais|\d)|inventario fisico|avaliacao patrimonial|captacao de recursos|processos judiciais|\bcr\b.{0,20}(radiolog|imagem)|sistema de digitalizacao (de imagens|radiogr)"
UST = r"\bust\b|\busts\b|unidades? de servicos? tecnicos?|pontos? de funcao|\bapf\b"
DEV = r"fabrica de software|desenvolvimento (e (manutencao|sustentacao) )?(de |do |dos )?(novos? )?(software|sistemas?|aplicativos?|aplicacoes|solucoes (tecnologica|digita)|portais?|plataforma)|\bsprints?\b|pontos? de historia|metodologia agil|desenvolvimento agil|\bsquads?\b|devops|testes? de software"
SUS = (r"sustentacao (de |dos |do )?(sistemas|software|aplicac|solucoes)|manutencao (evolutiva|corretiva|adaptativa|preventiva e corretiva|corretiva e evolutiva)[^.;]{0,40}(sistemas?|software|aplicac|solucao)"
       r"|(suporte tecnico|manutencao|atualizacao)[^.;]{0,30}(de |do |dos |ao |aos )(sistemas?|softwares?)|implantacao[^.;]{0,60}(sistemas?|softwares?|solucao tecnologica)"
       r"|(locacao|licenciamento|licencas? de uso|cessao (de )?(direito )?de uso|subscricao|provimento)[^.;]{0,70}(sistemas?|softwares?|solucao|plataforma)|software como servico|\bsaas\b|sistemas? (integrados? )?(de|para) gestao|\berp\b")
TIC = (r"service desk|help ?desk|central de servicos|outsourcing de (ti|infraestrutura)|data ?center|computacao em nuvem|servicos? de nuvem|nuvem (publica|privada|hibrida)|seguranca da informacao|ciberseguranca|\bsoc\b|\bnoc\b"
       r"|business intelligence|ciencia de dados|inteligencia artificial|banco de dados|infraestrutura de (ti|tecnologia)|servicos? (gerenciados|continuados|especializados) de (ti|tecnologia)|tecnologia da informacao e comunicacao|\btic\b"
       r"|servicos? (tecnicos? )?(especializados? )?(de|em) tecnologia da informacao|rede (logica|corporativa|de dados)|links? de (dados|internet)|internet dedicada|conectividade|transformacao digital|suporte tecnico (de|em|a|aos) (ti|informatica|usuarios)")
FORA = (r"aquisicao de (computador|notebook|equipamento|microcomputador|impressora|toner|cartucho|nobreak|switch|servidor|tablet|monitor)|material de informatica|equipamentos de informatica|radiolog|raio x|odontolog|veicul|combustivel|merenda|aliment"
        r"|\bobras?\b|pavimenta|reforma|medicament|uniforme|cftv|cameras?|alarme|motobomba|eventos|outsourcing de impressao|impressao|telefonia movel|aparelhos|mobiliario"
        r"|ar condicionado|climatiza|refrigera|elevador|gerador|incendio|hidraulic|eletric|predial|bombas?\b|nobreak|notebook|computador|laptop|desktop|microcomputador|switch|servidores? de rede|tablets?\b"
        r"|equipamentos|acessorios|insumos|materiais|material\b|microsoft|windows|office 365|antivirus|adobe|autodesk|oracle|vmware|kaspersky|fortinet|google workspace|red hat|veeam|uso perpetuo|certificado digital|acervo bibliografico|livros|aquisicao de .{0,25}servidores")
SOFT = re.compile(r"software|sistemas? (de |para )?(informac|informatiz|gestao|web|integrad|eletronico|corporativ|legad)|sistemas? de gestao|aplicativ|plataforma (digital|web|integrada|tecnologica|de gestao)|solucao (tecnologica|integrada de gestao|de software|web)|\berp\b|\bsaas\b|portal (web|institucional|da transparencia)|tecnologia da informacao")
CATS = [("doc", "Digitalização e GED", "#1BA4E0", "#DDF1FB"), ("ust", "UST e ponto de função", "#F7941D", "#FEEFD9"),
        ("dev", "Desenvolvimento · sprint e fábrica", "#E91E78", "#FCE4F0"), ("sus", "Manutenção e sustentação de sistemas", "#8E44AD", "#F1E4F8"),
        ("tic", "Serviços de TIC", "#E53935", "#FDE5E4")]
RX = {"doc": re.compile(DOC), "ust": re.compile(UST), "dev": re.compile(DEV), "sus": re.compile(SUS), "tic": re.compile(TIC)}
RX_DOC_FORA, RX_FORA = re.compile(DOC_FORA), re.compile(FORA)


def categoria(objeto, itens_txt=""):
    o = nm(objeto); t = nm(itens_txt)
    if RX["doc"].search(o) and not RX_DOC_FORA.search(o):
        return "doc"
    if RX["ust"].search(o) or RX["ust"].search(t):
        return "ust"
    if RX_FORA.search(o):
        return None
    for k in ("dev", "sus", "tic"):
        if RX[k].search(o) and (k == "tic" or SOFT.search(o)):
            return k
    return None
