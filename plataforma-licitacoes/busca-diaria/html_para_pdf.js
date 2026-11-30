// Converte o HTML do relatório em PDF A4 com o Chromium do Playwright (fundo e cores preservados).
// Uso: node html_para_pdf.js entrada.html saida.pdf
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const [, , ent, sai] = process.argv;
  const b = await chromium.launch();
  const p = await b.newPage();
  await p.goto('file://' + path.resolve(ent), { waitUntil: 'networkidle', timeout: 120000 });
  await p.evaluate(() => document.fonts.ready); await p.waitForFunction(() => !document.getElementById('pool') || document.body.dataset.pronto === '1', null, { timeout: 120000 }).catch(() => {});
  await p.pdf({ path: sai, format: 'A4', printBackground: true, margin: { top: 0, right: 0, bottom: 0, left: 0 } });
  await b.close();
  console.log('ok', sai);
})();
