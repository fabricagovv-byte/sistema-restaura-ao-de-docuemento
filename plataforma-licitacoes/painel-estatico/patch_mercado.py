"""App: seção '📊 Mercado — microfilme × digitalização' (contratos públicos do PNCP: quantos, quanto, faixas de valor,
anos, estados, quem ganha e os maiores contratos). Lê mercado.json (gerado por busca-diaria/mercado_resumo) publicado ao lado.
Uso: python3 patch_mercado.py painel.html"""
import sys

p = sys.argv[1]
t = open(p).read()
if 'id="merc-sec"' in t:
    print("já tem"); sys.exit()

SEC = """
<style>
#merc-sec .merc-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 420px), 1fr)); gap: 1rem; }
#merc-sec .merc-col { background: var(--surface); border: 1px solid var(--line); border-radius: 8px; padding: .9rem; min-width: 0; }
#merc-sec .merc-col h3 { margin: 0 0 .5rem; }
#merc-sec .kpis4 { display: grid; grid-template-columns: repeat(2, 1fr); gap: .5rem; margin-bottom: .8rem; }
#merc-sec .kpis4 div { background: var(--accent-soft); border-radius: 6px; padding: .5rem .6rem; }
#merc-sec .kpis4 b { display: block; font-size: 1.15rem; }
#merc-sec .kpis4 span { font-size: .82rem; color: var(--muted); }
#merc-sec .barra { display: grid; grid-template-columns: 8.5rem 1fr 3rem; align-items: center; gap: .4rem; font-size: .85rem; margin: .15rem 0; }
#merc-sec .barra i { display: block; height: .75rem; background: var(--accent); border-radius: 3px; }
#merc-sec .barra em { font-style: normal; text-align: right; color: var(--muted); }
#merc-sec h4 { margin: .9rem 0 .3rem; font-size: .95rem; }
#merc-sec .tab { overflow-x: auto; }
#merc-sec table { border-collapse: collapse; width: 100%; font-size: .84rem; }
#merc-sec th, #merc-sec td { border-bottom: 1px solid var(--line); padding: .25rem .35rem; text-align: left; vertical-align: top; }
#merc-sec td.n { text-align: right; white-space: nowrap; }
</style>
  <section class="panel" id="merc-sec" aria-labelledby="h-merc">
    <h2 id="h-merc">📊 Mercado — microfilme × digitalização</h2>
    <p class="lede">Contratos públicos publicados no PNCP com esses objetos (amostra da busca do PNCP), separados: <b>microfilme</b> (o objeto cita microfilmagem) e <b>digitalização</b> (sem microfilme). Tirados: outsourcing de impressão e compras de equipamento. <span id="merc-info"></span></p>
    <div class="merc-grid" id="merc-grid"><p>Carregando…</p></div>
  </section>
"""

JS = r"""
<script>
(() => {
  const el = document.getElementById("merc-grid"); if (!el) return;
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const nf = (v, d) => v.toLocaleString("pt-BR", { minimumFractionDigits: d, maximumFractionDigits: d });
  const brl = (v) => !v ? "—" : v >= 1e6 ? `R$ ${nf(v / 1e6, 2)} mi` : `R$ ${nf(v / 1e3, 1)} mil`;
  const barras = (L) => { const mx = Math.max(1, ...L.map((x) => x[1])); return L.map(([k, n]) => `<div class="barra"><span>${esc(k)}</span><i style="width:${Math.max(2, 100 * n / mx)}%"></i><em>${n}</em></div>`).join(""); };
  const col = (titulo, o) => `<div class="merc-col"><h3>${titulo}</h3>
    <div class="kpis4"><div><b>${o.n}</b><span>contratos</span></div><div><b>${brl(o.total)}</b><span>soma dos contratos</span></div>
    <div><b>${brl(o.mediana)}</b><span>contrato típico (mediana)</span></div><div><b>${o.n_forn}</b><span>empresas diferentes</span></div></div>
    <h4>Tamanho dos contratos</h4>${barras(o.faixas)}
    <h4>Contratos por ano (assinatura)</h4>${barras(o.anos)}
    <h4>Estados que mais contratam</h4>${barras(o.ufs)}
    <h4>Quem mais ganha</h4><div class="tab"><table><thead><tr><th>Empresa</th><th>Contr.</th><th>Soma</th><th>UFs</th></tr></thead><tbody>
      ${o.fornecedores.slice(0, 12).map((f) => `<tr><td>${esc(f[0])}<br><small>${esc(f[1] || "")}</small></td><td class="n">${f[2]}</td><td class="n">${brl(f[3])}</td><td>${esc(f[4].join(", "))}</td></tr>`).join("")}</tbody></table></div>
    <h4>Maiores contratos</h4><div class="tab"><table><thead><tr><th>Valor</th><th>Órgão</th><th>Empresa</th><th>Ano</th></tr></thead><tbody>
      ${o.maiores.slice(0, 10).map((r) => `<tr><td class="n"><a href="${esc(r.link)}" target="_blank" rel="noopener">${brl(r.v)}</a></td><td>${esc(r.org)}/${esc(r.uf)}<br><small>${esc(r.obj.slice(0, 110))}</small></td><td>${esc(r.forn)}</td><td>${esc((r.ass || "").slice(0, 4))}</td></tr>`).join("")}</tbody></table></div></div>`;
  fetch("mercado.json").then((r) => r.json()).then((M) => {
    el.innerHTML = col("🎞️ Microfilme", M.micro) + col("📄 Digitalização (sem microfilme)", M.digi);
    if (M.gerado) document.getElementById("merc-info").textContent = `Levantamento de ${M.gerado}.`;
  }).catch(() => { el.innerHTML = "<p>Não consegui carregar o mercado.</p>"; });
})();
</script>
"""


def rep(a, b):
    global t
    assert t.count(a) == 1, a[:70]
    t = t.replace(a, b)


rep('<a href="#busca">Buscar</a>', '<a href="#merc-sec">📊 Mercado</a><a href="#busca">Buscar</a>')
rep('  <section class="panel" id="busca"', SEC + '\n  <section class="panel" id="busca"')
t = t + JS
open(p, "w").write(t)
print("ok")
