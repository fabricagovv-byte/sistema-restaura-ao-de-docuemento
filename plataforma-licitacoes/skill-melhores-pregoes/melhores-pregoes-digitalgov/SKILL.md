---
name: melhores-pregoes-digitalgov
description: Busca, filtra e entrega os melhores pregões e licitações abertas no Brasil para a DigitalGov (digitalização, indexação, gestão documental/GED, organização documental, desenvolvimento, manutenção e sustentação de software, fábrica de software, UST, ponto de função, sprint, horas técnicas, fixo mensal, TIC, service desk, BI/IA, nuvem, consultoria TIC, EAD, pesquisa, software de saúde). Use quando pedirem "melhores pregões", "licitações", "estações" (ditado por voz), "busque hoje/amanhã/semana", "palavras-chave", "UST", "PF", "fixo mensal" ou qualquer busca de editais no PNCP para a DigitalGov.
---

# Melhores pregões DigitalGov

Coleta todas as licitações com proposta aberta no PNCP (API oficial), aplica o filtro rigoroso da DigitalGov, separa por palavra-chave e dá uma nota de 0 a 10 a cada uma. Entrega uma lista pronta para o chat com o link de cada licitação.

## Como rodar

1. Confira a rede: `curl -sS -o /dev/null -w "%{http_code}\n" "https://pncp.gov.br/api/consulta/v1/contratacoes/proposta?dataFinal=20991231&codigoModalidadeContratacao=6&pagina=1&tamanhoPagina=10"`. Precisa dar 200. Se der bloqueio de proxy ou "host not allowed", peça ao usuário para liberar `pncp.gov.br` (e `www.pncp.gov.br`) na rede do ambiente. Não use outro site no lugar.
2. Rode o script, escolhendo o período pelo pedido:

   | Pedido | Comando |
   |---|---|
   | tudo aberto, Brasil inteiro | `python3 scripts/melhores_pregoes.py` |
   | "hoje" | `python3 scripts/melhores_pregoes.py --hoje` |
   | "amanhã" | `python3 scripts/melhores_pregoes.py --amanha` |
   | "semana", "semana que vem" | `python3 scripts/melhores_pregoes.py --semana` (ou `--ate AAAA-MM-DD`) |
   | um estado ou alguns | acrescente `--ufs MG` ou `--ufs MG,SP` (mais rápido) |
   | uma palavra só | acrescente `--palavra "digitalização"` (ou "UST", "fixo mensal", "ponto de função"...) |
   | ranking mais largo | `--min-nota 6` (padrão 7) |
   | lista completa por palavra | `--por-palavra 0` (padrão 15 por palavra) |

   O Brasil inteiro leva de 10 a 25 minutos (são cerca de 25 mil licitações abertas). Com `--ufs` leva cerca de 1 minuto por estado pequeno. Rode em segundo plano se a ferramenta deixar, e avise o usuário que está buscando.
3. Leia `saida_.../melhores.md`. Ele já vem pronto para o chat: o ranking "🏆 Mais qualidade" com nota, data, cidade, valor, linha, alertas, objeto, os 3 maiores itens e o link; depois a separação por palavra-chave.
4. Entregue no chat em português, curto. Anexe `aprovadas.csv` (todas as aprovadas, com itens e links, abre no Excel) e, se pedirem o que saiu, `fora.csv`.

## Regras de entrega (obrigatórias)

- **Cada licitação leva o seu próprio link do PNCP, na mesma linha.** Nunca escreva "links acima", "ver lista anterior" nem agrupe links.
- Nunca invente dado. Valor sem informação sai como "sigiloso" ou "não informado". Item que o PNCP não publicou: "itens não publicados no PNCP".
- Sempre mostre: data e hora da disputa (horário de Brasília), cidade/UF, valor, objeto curto, link. Quando pedirem itens: quantidade, unidade, valor unitário e total de cada item.
- Ordem padrão: pela nota; dentro de cada palavra-chave, pela nota e depois pelo valor. Se pedirem "maiores", ordene pelo valor.
- Avise as que fecham em menos de 48 h.
- Não contorne CAPTCHA, login ou Cloudflare. Use só a API pública do PNCP e os links oficiais.

## Filtro rigoroso (o script já aplica)

Sai: suspensa, revogada ou anulada (o script confere de novo no PNCP, na hora, cada aprovada), produto/equipamento/hardware, impressão e gráfica, internet/telefonia, locação de equipamento e comodato, garantia ou renovação de licença, valor simbólico (abaixo de R$ 1.000), microfilme, credenciamento só de pessoa física/MEI, material acima de 30% do valor, licença/locação sem SaaS.

Fica com alerta: SaaS (pode, desde que tenha serviço), lote misto (só parte do valor é serviço nosso), item de licença ou nuvem no lote, credenciamento de pessoa jurídica, prazo muito longo.

UST e PF só contam quando a **unidade do item** é UST ou ponto de função. A unidade genérica "serviço técnico" aparece como "Provável UST (confirmar no edital)".

## Nota de 0 a 10

Base: o peso da linha principal (Digitalização 10, Indexação/GED/Organização 9-10, Desenvolvimento/Manutenção/Sustentação/Fábrica/UST/PF 9, Fixo mensal e Horas 8, TIC 6, Nuvem 4...), mais até 1,5 por outras linhas fortes. Ganha pontos por valor alto (até +3,5 acima de R$ 10 mi) e por ter preço por item. Perde pontos por material, SaaS, lote misto, licença, nuvem no lote, credenciamento, prazo muito longo e por fechar em menos de 24 ou 48 h. Nota 7 ou mais entra no ranking "Mais qualidade".

## Palavras ditadas por voz (o usuário fala, não digita)

estações = licitações · intes = itens · zoip/xzip = zip · o mata = o mapa · fixo mensla = fixo mensal · ftewate = software · usar = UST · chega = chave (palavra-chave) · baril = Brasil · fioltrage = filtragem · btaso = brasão · ciminas = CIMINAS (consórcio de MG).

## Quem é o cliente

DigitalGov/FÁBRICAGOV, perto de Alvorada de Minas/MG. Disputa licitações de serviço: digitalização, indexação, gestão documental, organização de arquivo, software (desenvolvimento, manutenção, sustentação, fábrica, service desk), TIC (nuvem, BI, IA, data center), EAD, pesquisa e consultoria TIC. Formas de preço: UST, PF, Sprint, fixo mensal, horas técnicas. Não faz microfilme.

## Arquivos

- `scripts/melhores_pregoes.py`: a busca, o filtro, a nota e a entrega.
- `scripts/busca_entrega.py`: o coletor do PNCP (todas as abertas, 27 UFs, todas as modalidades, com itens).
- `scripts/regras.py`: as regras de grupo usadas pelo coletor.

Só usa a biblioteca padrão do Python (testado no 3.11 e no 3.13). Não precisa instalar nada.
