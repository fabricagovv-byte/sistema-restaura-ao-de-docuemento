#!/bin/bash
# Fechamento da busca do dia em PDFs (modelo DigitalGov leve) + textos de WhatsApp com links. Confere todos os QR.
# Uso: bash fechar_pdfs.sh PASTA_DO_DIA DATA(AAAA-MM-DD)
#   PASTA_DO_DIA tem todas.json (todas_abertas.py) e documental/ultima.json (busca_diaria.py documental)
set -u
D=$1; DIA=$2
B=$(cd "$(dirname "$0")" && pwd)
REC=$(cd "$B/../docs/pesquisas/2026-11-30_digitalizacao-pdf/recursos" && pwd)   # logo e brasões
OUT=$D/entrega; mkdir -p "$OUT"
cd "$D"
GER="python3 $B/pdf_licitacoes.py $D/todas.json $D/documental"
PDF="node $B/html_para_pdf.js"
QR="python3 $B/conferir_qr.py"
cp -n cache.json geral.html.cache.json 2>/dev/null
run() {  # nome html env...
  local n=$1; shift
  env "$@" $GER "$n.html" "$REC" 2>&1 | grep -v detalhadas | tail -n 1 | cut -c1-200
  cp -f "$n.html.cache.json" cache.json 2>/dev/null
  $PDF "$n.html" "$n.pdf" > /dev/null
  echo -n "  $n: $(pdfinfo "$n.pdf" | awk '/Pages/{print $2}') págs · "; $QR "$n.pdf" "$(grep -o 'class="card ficha"' "$n.html" | wc -l)"
}
for n in geral doc ustdev sustic maiores tec_valor tec_qtd mensal; do [ -f cache.json ] && cp -f cache.json "$n.html.cache.json"; done
run geral RESUMO_JSON=geral.json
for n in doc ustdev sustic maiores tec_valor tec_qtd mensal; do cp -f cache.json "$n.html.cache.json"; done
run doc SO_CAT=doc
run ustdev SO_CAT=ust,dev
run sustic SO_CAT=sus,tic
run maiores TOP=20 TITULO1="As maiores" TITULO2="oportunidades"
run tec_valor SO_CAT=ust,dev,sus,tic SEM_NUVEM=1 RESUMO_JSON=tec.json TOP=20 TITULO1="Tecnologia" TITULO2="maior valor"
run tec_qtd SO_CAT=ust,dev,sus,tic SEM_NUVEM=1 TOP=20 ORDEM=qtd TITULO1="Tecnologia" TITULO2="maior quantidade"
run mensal MENSAL=1 RESUMO_JSON=mensal.json TOP=30 ORDEM=mensal TITULO1="Fixo mensal" TITULO2="de TI"
python3 "$B/textos_whatsapp.py" "$D" "$DIA"
cp geral.pdf "$OUT/Licitacoes-Abertas-$DIA.pdf"; cp doc.pdf "$OUT/1-Digitalizacao-e-GED-$DIA.pdf"; cp ustdev.pdf "$OUT/2-UST-PF-e-Desenvolvimento-$DIA.pdf"
cp sustic.pdf "$OUT/3-Sustentacao-e-Servicos-de-TI-$DIA.pdf"; cp maiores.pdf "$OUT/As-20-Maiores-$DIA.pdf"; cp tec_valor.pdf "$OUT/Tecnologia-maior-valor-sem-nuvem-$DIA.pdf"
cp tec_qtd.pdf "$OUT/Tecnologia-maior-quantidade-sem-nuvem-$DIA.pdf"; cp mensal.pdf "$OUT/Fixo-mensal-TI-30-maiores-$DIA.pdf"
echo "FECHADO $(TZ=America/Sao_Paulo date +%H:%M)"
