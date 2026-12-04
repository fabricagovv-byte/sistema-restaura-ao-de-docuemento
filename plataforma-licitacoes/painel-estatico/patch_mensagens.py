"""App: seção '📲 Mensagens por palavra-chave' — uma aba por palavra (e Novas / Fecham até amanhã), cada licitação num cartão
completo e botão para copiar a mensagem de WhatsApp (de uma licitação ou da palavra inteira). Lê mensagens.json
(gerado por busca-diaria/varredura_rapida.py), publicado ao lado da página.
Uso: python3 patch_mensagens.py painel.html"""
import sys

p = sys.argv[1]
t = open(p).read()
if 'id="msg-sec"' in t:
    print("já tem"); sys.exit()

CSS = """
<style>
#msg-sec .msg-top { display: flex; flex-wrap: wrap; gap: .5rem; align-items: center; margin: .6rem 0; }
#msg-sec .msg-top select { font: inherit; padding: .35rem .5rem; border: 1px solid var(--line); border-radius: 6px; background: var(--surface); color: var(--ink); }
#msg-sec .msg-chips { display: flex; flex-wrap: wrap; gap: .35rem; margin: .5rem 0 .8rem; }
#msg-sec .msg-chips button { font: inherit; font-size: .9rem; padding: .35rem .7rem; border-radius: 999px; border: 1px solid var(--line); background: var(--surface); color: var(--ink); cursor: pointer; }
#msg-sec .msg-chips button[aria-pressed="true"] { background: var(--accent); border-color: var(--accent); color: #fff; }
#msg-sec .msg-chips .sep { flex-basis: 100%; height: 0; }
#msg-sec .msg-resumo { background: var(--accent-soft); border-radius: 8px; padding: .7rem .9rem; margin-bottom: .8rem; line-height: 1.5; }
#msg-sec .msg-lista { display: grid; gap: .8rem; }
#msg-sec .msg-card { background: var(--surface); border: 1px solid var(--line); border-left: 4px solid var(--accent); border-radius: 8px; padding: .8rem .9rem; min-width: 0; }
#msg-sec .msg-card.urg { border-left-color: var(--bad); }
#msg-sec .msg-card h3 { margin: 0 0 .3rem; font-size: 1.05rem; text-wrap: balance; }
#msg-sec .msg-card .val { font-size: 1.15rem; font-weight: 700; color: var(--ok); }
#msg-sec .msg-card dl { display: grid; grid-template-columns: max-content 1fr; gap: .15rem .6rem; margin: .5rem 0; font-size: .93rem; }
#msg-sec .msg-card dt { color: var(--muted); }
#msg-sec .msg-card dd { margin: 0; min-width: 0; overflow-wrap: anywhere; }
#msg-sec .msg-card .obj { font-size: .93rem; line-height: 1.45; margin: .4rem 0; }
#msg-sec .msg-card .tag { display: inline-block; font-size: .78rem; padding: .05rem .45rem; border-radius: 999px; background: var(--off-bg); color: var(--off); margin-left: .3rem; vertical-align: middle; }
#msg-sec .msg-card .tag.nova { background: var(--warn-bg); color: var(--warn); }
#msg-sec .msg-card .tag.met { background: var(--ok-bg); color: var(--ok); }
#msg-sec .msg-itens { overflow-x: auto; margin: .3rem 0; }
#msg-sec .msg-itens table { border-collapse: collapse; font-size: .85rem; width: 100%; }
#msg-sec .msg-itens th, #msg-sec .msg-itens td { border-bottom: 1px solid var(--line); padding: .25rem .4rem; text-align: left; vertical-align: top; }
#msg-sec .msg-itens td.n { text-align: right; white-space: nowrap; }
#msg-sec .msg-acoes { display: flex; flex-wrap: wrap; gap: .4rem; margin-top: .5rem; }
#msg-sec .msg-acoes a, #msg-sec .msg-acoes button { font: inherit; font-size: .88rem; padding: .35rem .7rem; border-radius: 6px; border: 1px solid var(--accent); background: var(--surface); color: var(--accent); text-decoration: none; cursor: pointer; }
#msg-sec .msg-acoes button.copiar { background: var(--accent); color: #fff; }
#msg-sec textarea.msg-txt { width: 100%; min-height: 14rem; font: .85rem/1.4 ui-monospace, Menlo, Consolas, monospace; border: 1px solid var(--line); border-radius: 6px; padding: .5rem; background: var(--surface); color: var(--ink); box-sizing: border-box; }
#msg-sec .msg-ok { color: var(--ok); font-weight: 600; font-size: .9rem; }
</style>
"""

SEC = """
  <section class="panel" id="msg-sec" aria-labelledby="h-msg">
    <h2 id="h-msg">📲 Mensagens por palavra-chave</h2>
    <p class="lede"><b>⭐ Melhores</b> (nota de 0 a 100: valor, prazo para preparar, distância de Alvorada de Minas, métrica UST/PF/Sprint e foco) e <b>💰 Maiores</b> (acima de R$ 1 milhão) primeiro; depois uma aba para cada palavra-chave, sem misturar. Cada licitação vem num cartão completo (valor, datas, distância, plataforma, itens e links) com botão para <b>copiar a mensagem de WhatsApp</b>. <span id="msg-gerado"></span></p>
    <div class="msg-chips" id="msg-chips" role="group" aria-label="Palavra-chave"></div>
    <div class="msg-top">
      <label>Ordenar <select id="msg-ordem"><option value="nota">Melhor nota ⭐</option><option value="fe">Fecha primeiro</option><option value="v">Maior valor</option><option value="km">Mais perto de Alvorada de Minas</option></select></label>
      <button type="button" class="mais" id="msg-copiar-tudo">📋 Copiar mensagem da palavra inteira</button>
      <button type="button" class="mais" id="msg-ver-texto">Ver texto da mensagem</button>
      <span class="msg-ok" id="msg-ok" aria-live="polite"></span>
    </div>
    <textarea class="msg-txt" id="msg-txt" hidden readonly aria-label="Texto da mensagem"></textarea>
    <div class="msg-resumo" id="msg-resumo"></div>
    <div class="msg-lista" id="msg-lista"><p>Carregando…</p></div>
  </section>
"""

JS = r"""
<script>
(() => {
  const $m = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const nf = (v, d) => v.toLocaleString("pt-BR", { minimumFractionDigits: d, maximumFractionDigits: d });
  const brl = (v) => !v ? "valor não informado" : v >= 1e6 ? `R$ ${nf(v / 1e6, 2)} mi` : `R$ ${nf(v / 1e3, 1)} mil`;
  const brlx = (v) => v ? v.toLocaleString("pt-BR", { style: "currency", currency: "BRL" }) : "—";
  const dt = (s) => s ? `${s.slice(8, 10)}/${s.slice(5, 7)}/${s.slice(0, 4)} ${s.slice(11, 16)}` : "NÃO INFORMADO";
  const qtd = (q) => q == null ? "" : Number.isInteger(q) ? q : (Number.isInteger(+q) ? +q : nf(+q, 2));
  const agora = () => new Date(Date.now() - 3 * 3600e3).toISOString().slice(0, 16);
  const amanha = () => new Date(Date.now() - 3 * 3600e3 + 864e5).toISOString().slice(0, 10);
  let M = null, sel = 0;
  let ordem = "nota";
  try { sel = +(localStorage.getItem("msg-sel2") || 0); ordem = localStorage.getItem("msg-ordem2") || "nota"; } catch (e) { /* sem storage */ }

  // nota 0-100: valor (até 40), prazo para preparar (até 15), distância de Alvorada de Minas (até 20), métrica UST/PF/Sprint (15), foco doc/desenvolvimento (até 10)
  function nota(r) {
    let s = r.v ? Math.min(40, Math.max(0, 10 * Math.log10(r.v / 2e4))) : 0;
    const d = (new Date(r.fe + ":00-03:00") - Date.now()) / 864e5;
    s += d >= 5 && d <= 30 ? 15 : d >= 3 ? 8 : 0;
    const k = typeof r.km === "number" ? r.km : 9999;
    s += k <= 300 ? 20 : k <= 600 ? 12 : k <= 1000 ? 6 : 0;
    if (r.m.some((x) => ["UST", "PF", "Sprint"].includes(x))) s += 15;
    s += r.cat === "Digitalização/GED" ? 10 : ["Desenvolvimento", "UST/PF"].includes(r.cat) ? 8 : 0;
    return Math.round(s);
  }
  function semRepetir(cs) {  // mesma licitação publicada em dobro (mesmo município e valor)
    const vis = new Set(); return cs.filter((c) => { const r = M.reg[c], k = r.uf + r.mun + r.v; if (r.v && vis.has(k)) return false; vis.add(k); return true; });
  }
  function grupos() {
    const ab = Object.keys(M.reg).filter((c) => M.reg[c].fe > agora());
    const G = [["⭐ Melhores", semRepetir([...ab].sort((a, b) => nota(M.reg[b]) - nota(M.reg[a]))).slice(0, 15)],
      ["💰 Maiores", semRepetir(ab.filter((c) => M.reg[c].v >= 1e6).sort((a, b) => M.reg[b].v - M.reg[a].v)).slice(0, 15)], ["🆕 Novas", ab.filter((c) => M.reg[c].nova)], ["⏰ Fecham até amanhã", ab.filter((c) => M.reg[c].fe.slice(0, 10) <= amanha())]];
    for (const [nome, cs] of M.palavras) G.push([nome, cs.filter((c) => M.reg[c] && M.reg[c].fe > agora())]);
    return G;
  }
  function ordenar(cs) {
    const k = (c) => M.reg[c];
    return [...cs].sort((a, b) => ordem === "nota" ? nota(k(b)) - nota(k(a)) : ordem === "v" ? (k(b).v || 0) - (k(a).v || 0) : ordem === "km" ? (+k(a).km || 9e9) - (+k(b).km || 9e9) : k(a).fe.localeCompare(k(b).fe));
  }
  function textoUm(r, i) {
    const L = [`*${i}. ${r.mun}/${r.uf}*${r.nova ? " 🆕" : ""} · ${r.cat} · ⭐ nota ${nota(r)}/100`, `🏛️ *Órgão:* ${r.org}${r.un && r.un.toLowerCase() !== r.org.toLowerCase() ? " — " + r.un : ""}`,
      `📌 *Modalidade:* ${r.mod}${r.num ? " nº " + r.num : ""}${r.disp ? " · " + r.disp : ""}${r.srp ? " · Registro de Preços" : ""}${r.proc ? " · Processo " + r.proc : ""}`,
      `💰 *Valor estimado:* ${brl(r.v)}${r.m.length ? " · 📏 Métrica: " + r.m.join(", ") : ""}`, `🟢 *Abre:* ${dt(r.ab)}`, `🔴 *Fecha:* ${dt(r.fe)}`,
      `📍 *Distância:* ${r.km} km de Alvorada de Minas/MG`, `🖥️ *Plataforma:* ${r.plat || "NÃO LOCALIZADO"}`, `📝 *Objeto:* ${r.obj.slice(0, 500)}`];
    if (r.it.length) {
      L.push(`📦 *Itens (${r.nit}):*`);
      r.it.slice(0, 8).forEach((x, j) => L.push(`   ${j + 1}. ${qtd(x[0])} ${x[1]} — ${x[2].slice(0, 110)}${x[3] ? " — unit. " + brl(x[3]) : ""} — total ${brl(x[4])}`));
      if (r.nit > 8) L.push(`   … e mais ${r.nit - 8} itens no edital`);
    }
    L.push(`🔗 *Edital (PNCP):* ${r.lp}`);
    if (r.ld) L.push(`🔗 *Disputa:* ${r.ld}`);
    return L.join("\n");
  }
  function textoGrupo(nome, cs) {
    const soma = cs.reduce((s, c) => s + (M.reg[c].v || 0), 0);
    const h = new Date(Date.now() - 3 * 3600e3).toISOString();
    const cab = [`🔑 *${nome.replace(/^[^\p{L}]+/u, "").toUpperCase()}*`, `📅 Licitações com proposta aberta · ${h.slice(8, 10)}/${h.slice(5, 7)}/${h.slice(0, 4)} · PNCP`, "",
      `📊 *${cs.length} licitação(ões)* · soma estimada *${brl(soma)}*`, "", "━━━━━━━━━━━━━━━", ""];
    return cab.join("\n") + cs.map((c, i) => textoUm(M.reg[c], i + 1)).join("\n\n━━━━━━━━━━━━━━━\n\n") + "\n\n_DigitalGov · dados oficiais do PNCP · confira sempre o edital_";
  }
  async function copiar(txt) {
    try { await navigator.clipboard.writeText(txt); $m("msg-ok").textContent = "✅ Mensagem copiada — cole no WhatsApp"; }
    catch (e) { const ta = $m("msg-txt"); ta.value = txt; ta.hidden = false; ta.focus(); ta.select(); $m("msg-ok").textContent = "Texto selecionado: use Copiar do seu aparelho"; }
    setTimeout(() => { $m("msg-ok").textContent = ""; }, 4000);
  }
  function render() {
    const G = grupos(); if (sel >= G.length) sel = 0;
    if (!G[sel][1].length) { const k = G.findIndex((g) => g[1].length); if (k >= 0) sel = k; }
    $m("msg-chips").innerHTML = G.map(([n, cs], i) => `${i === 2 || i === 4 ? '<span class="sep"></span>' : ""}<button type="button" data-i="${i}" aria-pressed="${i === sel}">${esc(n.split(" – ")[0])} · ${cs.length}</button>`).join("");
    const [nome, cs0] = G[sel]; const cs = ordenar(cs0);
    const soma = cs.reduce((s, c) => s + (M.reg[c].v || 0), 0);
    const perto = [...cs].sort((a, b) => (+M.reg[a].km || 9e9) - (+M.reg[b].km || 9e9))[0];
    const prim = [...cs].sort((a, b) => M.reg[a].fe.localeCompare(M.reg[b].fe))[0];
    $m("msg-resumo").innerHTML = cs.length ? `<b>${esc(nome)}</b> · <b>${cs.length}</b> licitação(ões) abertas · soma estimada <b>${brl(soma)}</b> · ${cs.filter((c) => M.reg[c].nova).length} 🆕<br>⏰ Fecha primeiro: <b>${esc(M.reg[prim].mun)}/${M.reg[prim].uf}</b> em ${dt(M.reg[prim].fe)} · 📍 Mais perto: <b>${esc(M.reg[perto].mun)}/${M.reg[perto].uf}</b> (${M.reg[perto].km} km)` : `<b>${esc(nome)}</b>: nenhuma licitação aberta agora (NÃO LOCALIZADO).`;
    const am = amanha();
    $m("msg-lista").innerHTML = cs.map((c, i) => { const r = M.reg[c]; return `<article class="msg-card${r.fe.slice(0, 10) <= am ? " urg" : ""}">
      <h3>${i + 1}. ${esc(r.mun)}/${r.uf}${r.nova ? '<span class="tag nova">🆕 nova</span>' : ""}<span class="tag met">⭐ nota ${nota(r)}</span><span class="tag">${esc(r.cat)}</span>${r.m.map((x) => `<span class="tag met">📏 ${esc(x)}</span>`).join("")}</h3>
      <div class="val">${brl(r.v)}</div>
      <dl><dt>Órgão</dt><dd>${esc(r.org)}${r.un && r.un.toLowerCase() !== r.org.toLowerCase() ? " — " + esc(r.un) : ""}</dd>
      <dt>Modalidade</dt><dd>${esc(r.mod)}${r.num ? " nº " + esc(r.num) : ""}${r.disp ? " · " + esc(r.disp) : ""}${r.srp ? " · Registro de Preços" : ""}</dd>
      ${r.proc ? `<dt>Processo</dt><dd>${esc(r.proc)}</dd>` : ""}
      <dt>Abre</dt><dd>${dt(r.ab)}</dd><dt>Fecha</dt><dd><b>${dt(r.fe)}</b></dd>
      <dt>Distância</dt><dd>${r.km} km de Alvorada de Minas</dd><dt>Plataforma</dt><dd>${esc(r.plat || "NÃO LOCALIZADO")}</dd></dl>
      <p class="obj"><b>Objeto:</b> ${esc(r.obj)}</p>
      ${r.it.length ? `<details><summary>📦 ${r.nit} item(ns)</summary><div class="msg-itens"><table><thead><tr><th>#</th><th>Qtd</th><th>Descrição</th><th>Unit.</th><th>Total</th></tr></thead><tbody>${r.it.map((x, j) => `<tr><td>${j + 1}</td><td class="n">${qtd(x[0])} ${esc(x[1])}</td><td>${esc(x[2])}</td><td class="n">${brlx(x[3])}</td><td class="n">${brlx(x[4])}</td></tr>`).join("")}</tbody></table>${r.nit > r.it.length ? `<p>… e mais ${r.nit - r.it.length} itens no edital.</p>` : ""}</div></details>` : ""}
      <div class="msg-acoes"><button type="button" class="copiar" data-c="${esc(c)}" data-i="${i + 1}">📋 Copiar esta mensagem</button><a href="${esc(r.lp)}" target="_blank" rel="noopener">Edital no PNCP</a>${r.ld ? `<a href="${esc(r.ld)}" target="_blank" rel="noopener">Sala de disputa</a>` : ""}</div>
    </article>`; }).join("") || "<p>Nenhuma licitação aberta nesta palavra-chave.</p>";
    $m("msg-txt").value = textoGrupo(nome, cs);
  }
  async function carregar() {
    try { M = await (await fetch("mensagens.json")).json(); }
    catch (e) { $m("msg-lista").innerHTML = "<p>Não consegui carregar as mensagens.</p>"; return; }
    $m("msg-gerado").textContent = `Varredura de ${dt(M.gerado)}.`;
    $m("msg-ordem").value = ordem;
    render();
  }
  $m("msg-chips").addEventListener("click", (ev) => { const b = ev.target.closest("button"); if (!b) return; sel = +b.dataset.i; try { localStorage.setItem("msg-sel2", sel); } catch (e) { /* */ } render(); });
  $m("msg-ordem").addEventListener("change", (ev) => { ordem = ev.target.value; try { localStorage.setItem("msg-ordem2", ordem); } catch (e) { /* */ } render(); });
  $m("msg-lista").addEventListener("click", (ev) => { const b = ev.target.closest("button.copiar"); if (b) copiar(textoUm(M.reg[b.dataset.c], b.dataset.i)); });
  $m("msg-copiar-tudo").addEventListener("click", () => copiar($m("msg-txt").value));
  $m("msg-ver-texto").addEventListener("click", () => { const ta = $m("msg-txt"); ta.hidden = !ta.hidden; $m("msg-ver-texto").textContent = ta.hidden ? "Ver texto da mensagem" : "Esconder texto"; });
  carregar();
})();
</script>
"""


def rep(a, b):
    global t
    assert t.count(a) == 1, a[:70]
    t = t.replace(a, b)


rep('<a href="#busca">Buscar</a>', '<a href="#msg-sec">📲 Mensagens</a><a href="#busca">Buscar</a>')
rep('  <section class="panel" id="busca"', CSS + SEC + '\n  <section class="panel" id="busca"')
t = t + JS
open(p, "w").write(t)
print("ok")
