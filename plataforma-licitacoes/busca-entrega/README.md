# busca-entrega — como funciona a busca e a entrega de licitações

Este módulo é o código do fluxo usado para montar o painel, os relatórios, os calendários,
as fichas e os ZIPs de documentos. Ele consulta **só a API pública oficial do PNCP**
(pncp.gov.br): sem login, sem CAPTCHA e sem contornar bloqueios. O que o PNCP não informa
aparece como **"não informado"** ou **"sigiloso"**. Nada é inventado.

## Fluxo

```mermaid
flowchart LR
  A[coletar<br/>27 UFs × modalidades<br/>propostas abertas] --> B[filtrar<br/>palavras-chave, grupos,<br/>⭐ serviço, fixo mensal]
  R[(revisao.json<br/>revisão manual)] --> B
  B --> C[documentos<br/>baixa os arquivos<br/>do edital]
  C --> D[ficha<br/>itens + arquivos +<br/>trechos do edital]
  C --> E[entregar<br/>relatório, CSV,<br/>calendário .ics, ZIP]
  B --> F[painel<br/>filtros e busca]
```

| Etapa | O que faz | Onde grava |
|---|---|---|
| `coletar` | Percorre `/api/consulta/v1/contratacoes/proposta` para cada UF e modalidade (pregão, concorrência, dispensa, credenciamento...). **Confere a coleta:** página que falha é refeita, e cada UF × modalidade tem de trazer o total que o próprio PNCP informa; o que vier incompleto é refeito até 3 vezes e, se ainda faltar, aparece em `meta.json` (`incompletas`). Busca os itens das que parecem do ramo ou têm objeto genérico (cache em `itens_cache.json`). | `dados/AAAA-MM-DD_HHMM/abertas.json` |
| `filtrar` | Aplica `regras.py`: marca palavras-chave, métricas (UST, PF, Sprint, fixo mensal, horas técnicas), grupo e ⭐. Compara com a coleta anterior (novas, saíram, datas mudaram). | `relevantes.json`, `selecionadas.json`, `mudancas.json` |
| `documentos` | Baixa todos os arquivos do edital no PNCP (`/pncp-api/v1/.../arquivos`). Baixa só o que falta. | `dados/docs/<data>_<cidade>-<UF>_<seq>-<ano>/` |
| `ficha` | Atualiza os dados no PNCP, lista **todos** os itens e arquivos, extrai o texto dos documentos (PDF, OCR, ZIP, DOCX/ODT/XLSX) e mostra trechos por assunto: sessão, impugnação, julgamento, ME/EPP, vigência, atestados, índices, garantia, visita, prova de conceito, equipe, SLA, pagamento, proposta, local e subcontratação. | `entrega/ficha_<quando>.html` e `.zip` |
| `entregar` | Relatório HTML por dia, planilha CSV (abre no Excel), calendário `.ics` com alarmes 1 dia e 2 h antes, e ZIPs com os documentos por período (2 dias, 7 dias, 30 dias...). | `entrega/` |
| `painel` | **App com três opções: 📅 Hoje, 📌 Amanhã e 🔎 Buscar.** Em cada uma dá para ver só ⭐ nossos interesses, 🖥️ toda a tecnologia ou 🌎 tudo (todas as abertas do Brasil), com busca por palavras, UF, fixo mensal, UST/PF, grupos e “guardar”. Código em `app_painel.py`. | `painel.html` (e `todas.json` com `--separar`) |
| `tudo` | Faz tudo acima: coleta, filtra, entrega a semana com ZIP, ficha de amanhã e painel. | — |

## O que vira ⭐ (regras em `regras.py`)

1. **Fora do ramo, descarta:** obra, saúde (consultas, exames), limpeza, veículos, alimentação,
   microfilmagem etc. (`NAO_E_NOSSO`). Palavras fortes (digitalização, GED, UST, ponto de função,
   fábrica de software...) mantêm a licitação mesmo assim (`FORTES`).
2. **Grupo** (a ordem importa):
   impressão **P** → equipamento **Q** → internet/telefonia **F** → licença/locação/SaaS/ERP **L** →
   digitalização/gestão documental **D** → software sob medida **M** → EAD **E** → consultoria TIC **C** →
   serviços de TI **T**.
   Quando o objeto não diz nada além de "Serviços de TI", o código também olha os itens.
3. **⭐ = serviço da nossa linha:** grupos D, M, E, C, T ou K **e** não é "produto"
   (mais da metade do valor em material de verdade) **e** não cai em `NAO_ESTRELA`
   (kits, livros, certificado digital, CFTV...). L, Q, F e P **nunca** viram ⭐
   (sem locação, sem licença, sem produto).
4. **Fixo mensal:** itens de serviço com unidade "mês" ou objeto com "fixo mensal".
   Mostra, por exemplo, "12 meses × R$ 8.500,00".
5. **Revisão manual:** `dados/revisao.json` força a inclusão (`incluir`) ou a exclusão (`excluir`)
   de uma licitação pelo número de controle PNCP. As regras automáticas acertam a maior parte;
   a revisão cobre o resto.

### Conferência com a curadoria manual (14/12/2026, 33.927 licitações abertas)

| | Quantidade |
|---|---|
| ⭐ escolhidas à mão | 139 |
| Achadas pelas regras automáticas | 111 (80%) |
| Ajustadas pelo `revisao.json` | 28 incluídas e 118 excluídas |

## Como usar

É preciso **Python 3.12 ou mais novo**. A biblioteca padrão basta para coletar, filtrar,
entregar e montar o painel. Para ler o texto dos editais na `ficha`, instale o que puder:

```bash
pip install pymupdf           # texto de PDF
apt-get install tesseract-ocr tesseract-ocr-por   # OCR de PDF escaneado
apt-get install libreoffice   # .doc antigo
```

```bash
cd plataforma-licitacoes/busca-entrega

python3 busca_entrega.py tudo                       # o fluxo completo (Brasil inteiro, ~10 min)
python3 busca_entrega.py coletar --ufs MG,SP        # só alguns estados
python3 busca_entrega.py filtrar
python3 busca_entrega.py entregar --quando semana --zip
python3 busca_entrega.py ficha --quando amanha
python3 busca_entrega.py ficha --ids 18715383000140-1-000123/2026
python3 busca_entrega.py painel                      # app: Hoje / Amanhã / Buscar (um arquivo só)
python3 busca_entrega.py painel --separar           # app leve + todas.json (para publicar num servidor)

python3 test_regras.py                              # exemplos das regras (deve imprimir ok)
```

`--quando` aceita `hoje`, `amanha`, `semana`, `todas` ou uma data `AAAA-MM-DD`.
`--dados <pasta>` muda onde tudo é gravado.

### Arquivos opcionais em `dados/`

- `revisao.json`: `{"incluir": {"<id>": "motivo"}, "excluir": {"<id>": "motivo"}}`
- `resumos.json`: `{"<id>": "texto"}`, um resumo escrito à mão que aparece no topo da ficha.

## O que é automático e o que é manual

| Automático (este código) | Manual (feito na conversa) |
|---|---|
| Coleta, filtro, grupos, ⭐, fixo mensal, mudanças | Conferir casos duvidosos e registrar em `revisao.json` |
| Download dos documentos, ZIPs, calendário, CSV | Ler o edital e escrever o "Resumo do que pedem" (`resumos.json`) |
| Ficha com itens, arquivos e trechos por assunto | Publicar o painel como artefato |

## APIs usadas (todas públicas)

- Abertas: `GET /api/consulta/v1/contratacoes/proposta?dataFinal=AAAAMMDD&codigoModalidadeContratacao=N&uf=UF&pagina=P`
- Uma compra: `GET /api/consulta/v1/orgaos/{cnpj}/compras/{ano}/{seq}`
- Itens: `GET /api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{seq}/itens`
- Arquivos: `GET /pncp-api/v1/orgaos/{cnpj}/compras/{ano}/{seq}/arquivos`
