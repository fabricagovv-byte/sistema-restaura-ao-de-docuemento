"""Seção 'Por palavra-chave': um quadro separado por palavra, cada um com as PREMIADAS (melhores abertas agora:
nota da busca do dia + valor) e as que VÃO ABRIR (propostas ainda não começaram + previstas no plano de compras).
Usa a mesma lista do Brasil (brasil.json). Aplicar sobre painel_modelo.html que já tem a seção Brasil."""
import sys

p = sys.argv[1]
t = open(p).read()


def rep(a, b, n=1):
    global t
    assert t.count(a) == n, (a[:80], t.count(a))
    t = t.replace(a, b)


# 1) a seção Brasil passa a compartilhar a lista carregada
rep('''  const REGIAO = { N: "AC AM AP PA RO RR TO", NE: "AL BA CE MA PB PE PI RN SE", CO: "DF GO MS MT", SE: "ES MG RJ SP", S: "PR RS SC" };
  let marcadas''', '''  const REGIAO = { N: "AC AM AP PA RO RR TO", NE: "AL BA CE MA PB PE PI RN SE", CO: "DF GO MS MT", SE: "ES MG RJ SP", S: "PR RS SC" };
  window.BR_PALAVRAS = PALAVRAS;
  let marcadas''')
rep('''      preparar(); render();
''', '''      preparar(); render();
      window.BRASIL = BR; document.dispatchEvent(new CustomEvent("brasil-pronto"));
''')
rep('''  document.querySelector('a[href="#br-sec"]')?.addEventListener("click", carregar);
})();''', '''  document.querySelector('a[href="#br-sec"]')?.addEventListener("click", carregar);
  window.carregarBrasil = carregar;
})();''' + r'''
(function porPalavra() {
  const $ = (id) => document.getElementById(id);
  const semAc = (s) => String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
  const link = (c) => { const m = /^(\d{14})-\d-(\d+)\/(\d{4})$/.exec(c); return m ? `https://pncp.gov.br/app/editais/${m[1]}/${m[3]}/${+m[2]}` : "https://pncp.gov.br/app/editais"; };
  const mi = (v) => v >= 1e9 ? `R$ ${(v / 1e9).toFixed(2).replace(".", ",")} bi` : v >= 1e6 ? `R$ ${(v / 1e6).toFixed(1).replace(".", ",")} mi` : v > 0 ? `R$ ${Math.round(v / 1e3)} mil` : "";
  const SUS = 2e9, vv = (r) => r[5] > 0 && r[5] < SUS ? r[5] : 0;
  const val = (r) => r[5] >= SUS ? "valor a conferir" : r[5] > 0 ? mi(r[5]) : (r[6] ? "sigiloso" : "sem valor");
  const ddmm = (s) => `${s.slice(8, 10)}/${s.slice(5, 7)}`, ano = (s) => s.slice(0, 4) !== String(new Date().getFullYear()) ? "/" + s.slice(2, 4) : "";
  const iso = (d) => d ? `${d.slice(6, 10)}-${d.slice(3, 5)}-${d.slice(0, 2)}` : "";
  const agoraTxt = () => new Date(Date.now() - 3 * 3600e3).toISOString().slice(0, 16);
  const REGIAO = { N: "AC AM AP PA RO RR TO", NE: "AL BA CE MA PB PE PI RN SE", CO: "DF GO MS MT", SE: "ES MG RJ SP", S: "PR RS SC" };
  const PAD = ["UST", "ponto de função", "fábrica de software", "sustentação", "locação de sistema", "SaaS", "service desk", "digitalização", "gestão documental", "consultoria", "brita", "areia"];
  let sel = PAD.slice(), extras = [];
  try { const s = JSON.parse(localStorage.getItem("kw-sel") || "null"); if (Array.isArray(s)) sel = s; extras = JSON.parse(localStorage.getItem("br-pal-extra") || "[]"); } catch (e) {}
  const salvar = () => { try { localStorage.setItem("kw-sel", JSON.stringify(sel)); localStorage.setItem("br-pal-extra", JSON.stringify(extras)); } catch (e) {} };
  const lim = {}; let CARDS = [];
  // palavras cujo termo costuma estar nos itens/edital (não no objeto): usam também o que a busca do dia leu nos editais
  const TEMA_KW = [[/^(ust|unidades? de servicos? tecnicos?)$/, "ust", /UST/], [/^(ponto de funcao|pontos de funcao|pf)$/, "ust", /PF/], [/^(fabrica de software|horas tecnicas)$/, "ust", /UST|PF|horas/],
    [/^(digitalizacao|gestao documental|ged|indexacao|gestao arquivistica|tratamento documental|escaneamento|microfilmagem)$/, "documental", null], [/^(consultoria|assessoria|governanca|pdti)$/, "consultoria", null]];
  const casa = (w) => { const s = semAc(w).trim(); if (s.length <= 4) { const re = new RegExp("(^|[^a-z0-9])" + s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "([^a-z0-9]|$)"); return (x) => re.test(x); } return (x) => x.includes(s); };
  const temaDe = (B, c) => { for (const k in (B.temas || {})) { const x = B.temas[k].itens[c]; if (x) return x; } return null; };
  function desenharSel() {
    const grupos = { ...(window.BR_PALAVRAS || {}), ...(extras.length ? { "Minhas palavras": extras } : {}) };
    const todas = new Set(Object.values(grupos).flat());
    const soltas = sel.filter((w) => !todas.has(w)); if (soltas.length) grupos["Outras escolhidas"] = soltas;
    $("kw-chips").innerHTML = Object.entries(grupos).map(([g, ws]) => `<h4>${esc(g)}</h4><div class="chips">` +
      ws.map((w) => `<button type="button" data-kw="${esc(w)}" aria-pressed="${sel.includes(w)}">${esc(w)}</button>`).join("") + "</div>").join("");
    $("kw-sel-resumo").textContent = sel.length ? `${sel.length} quadro(s): ${sel.slice(0, 8).join(", ")}${sel.length > 8 ? "…" : ""}` : "(nenhuma escolhida)";
  }
  function linha(r, tipo, B) {
    const ag = agoraTxt(), ref = tipo === "avir" ? r[12] : r[7], tm = temaDe(B, r[0]);
    const urg = tipo === "prem" && ref <= new Date(Date.now() - 3 * 3600e3 + 2 * 864e5).toISOString().slice(0, 16);
    return `<li class="kw-l ${tipo}${urg ? " urg" : ""}"><span class="kw-d" title="${tipo === "avir" ? "Abre" : "Encerra"} ${esc(ddmm(ref))}"><small>${tipo === "avir" ? "abre" : "encerra"}</small><b>${esc(ddmm(ref))}${esc(ano(ref))}</b><small>${esc(ref.slice(11, 16))}</small></span>
      <span class="kw-t"><a href="${link(r[0])}" target="_blank" rel="noopener" title="${esc(r[8])}">${esc(r[1])}</a><small>${esc(r[2])}/${esc(r[3])} · ${esc(r[4])} · ${esc(r[8].slice(0, 110))}</small></span>
      <span class="kw-v">${esc(val(r))}${tm ? `<span class="br-nota" title="Nota da busca do dia">★ ${tm[0]}</span>` : ""}<button type="button" class="kw-cp" data-kw-cp="${esc(r[0])}" data-tipo="${tipo}" title="Copiar a mensagem desta licitação">📋 copiar</button></span></li>`;
  }
  function render() {
    const B = window.BRASIL;
    if (!B) { $("kw-conta").textContent = "Carregando a lista do Brasil…"; return; }
    const ag = agoraTxt(), hj = ag.slice(0, 10), uf = $("kw-uf").value, reg = $("kw-reg").value, ufs = reg ? new Set(REGIAO[reg].split(" ")) : null;
    const so = $("kw-so").value, vmin = +$("kw-vmin").value || 0;
    CARDS = sel.map((w) => {
      const okTxt = casa(w), sw = semAc(w).trim(), regra = TEMA_KW.find(([re]) => re.test(sw)), extra = new Set();
      if (regra && B.temas && B.temas[regra[1]]) Object.entries(B.temas[regra[1]].itens).forEach(([c, x]) => { if (!regra[2] || regra[2].test(x[1] || "")) extra.add(c); });
      const ok = (txt, c) => okTxt(txt) || extra.has(c), prem = [], avir = [];
      B.registros.forEach((r, i) => {
        if (r[7] <= ag || r.dataRuim) return; if (uf && r[3] !== uf) return; if (ufs && !ufs.has(r[3])) return;
        if (vmin && vv(r) < vmin) return; if (!ok(B.busca[i], r[0])) return;
        (r[12] && r[12] > ag ? avir : prem).push(r);
      });
      prem.sort((a, b) => ((temaDe(B, b[0]) || [0])[0] - (temaDe(B, a[0]) || [0])[0]) || vv(b) - vv(a));
      avir.sort((a, b) => a[12].localeCompare(b[12]) || vv(b) - vv(a));
      const prev = uf || reg ? [] : (B.previstas || []).filter((x) => (!x.data || iso(x.data) >= hj) && okTxt(semAc(`${x.nome} ${x.orgao} ${x.unidade}`)) && (!vmin || (x.valor || 0) >= vmin));
      return { w, prem, avir, prev };
    });
    const tot = CARDS.reduce((s, c) => s + c.prem.length + c.avir.length + c.prev.length, 0);
    $("kw-conta").textContent = sel.length ? `${fmt(sel.length)} palavra(s) · lista do PNCP de ${B.verificado_em.slice(8, 10)}/${B.verificado_em.slice(5, 7)} às ${B.verificado_em.slice(11, 16)} · ${fmt(tot)} licitações nos quadros (uma licitação pode aparecer em mais de um quadro).` : "Escolha uma ou mais palavras-chave acima para montar os quadros.";
    $("kw-resumo").innerHTML = CARDS.map((c, i) => `<a href="#kw-card-${i}"><b>${esc(c.w)}</b> 🏆 ${fmt(c.prem.length)} · 🔜 ${fmt(c.avir.length + c.prev.length)}</a>`).join("");
    $("kw-grid").innerHTML = CARDS.map((c, i) => {
      const n = lim[c.w] || +$("kw-n").value;
      const colP = so === "avir" ? "" : `<div><h4>🏆 Premiadas — abertas agora <small>(${fmt(c.prem.length)} · melhor nota e maior valor primeiro)</small></h4>${c.prem.length ? `<ol class="kw-lista">${c.prem.slice(0, n).map((r) => linha(r, "prem", B)).join("")}</ol>` : '<p class="kw-vazio">Nenhuma aberta agora com essa palavra.</p>'}</div>`;
      const colA = so === "prem" ? "" : `<div><h4>🔜 Vão abrir <small>(${fmt(c.avir.length)} com edital${c.prev.length ? ` + ${fmt(c.prev.length)} previstas` : ""} · data de abertura)</small></h4>${c.avir.length ? `<ol class="kw-lista">${c.avir.slice(0, n).map((r) => linha(r, "avir", B)).join("")}</ol>` : '<p class="kw-vazio">Nenhuma com abertura marcada para frente.</p>'}
        ${c.prev.length ? `<p class="kw-sub">Previstas no plano de compras (ainda sem edital)</p><ol class="kw-lista">${c.prev.slice(0, n).map((x) => `<li class="kw-l prev"><span class="kw-d"><small>prevista</small><b>${esc((x.data || "").slice(0, 5) || "—")}</b><small>${esc(x.ano || "")}</small></span><span class="kw-t"><a href="${esc(x.pca)}" target="_blank" rel="noopener">${esc(x.orgao)}</a><small>${esc(x.nome.slice(0, 120))}</small></span><span class="kw-v">${esc(mi(x.valor) || "sem valor")}</span></li>`).join("")}</ol>` : ""}</div>`;
      const mais = Math.max(c.prem.length, c.avir.length, c.prev.length) > n ? `<button type="button" class="mais" data-kw-mais="${esc(c.w)}">Mostrar mais neste quadro</button>` : "";
      return `<article class="kw-card" id="kw-card-${i}"><header><h3>${esc(c.w)}</h3><span class="kw-cont">🏆 ${fmt(c.prem.length)} premiadas · 🔜 ${fmt(c.avir.length)} vão abrir${c.prev.length ? ` · 📋 ${fmt(c.prev.length)} previstas` : ""}</span>
        <span class="kw-acoes"><button type="button" class="mais" data-kw-copiar="${i}" title="Copia o quadro: capa e uma mensagem separada por licitação">Copiar mensagens p/ WhatsApp</button><button type="button" class="mais" data-kw-tirar="${esc(c.w)}" aria-label="Tirar o quadro ${esc(c.w)}">Tirar</button></span></header>
        <div class="kw-cols${so ? " uma" : ""}">${colP}${colA}</div>${mais}</article>`;
    }).join("");
  }
  const SEMANA = ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"], LINHA = "━━━━━━━━━━━━━━━━", SEP = "\n\n════════════════════\n\n";
  const quando = (s) => { const d = new Date(s.slice(0, 16) + ":00"), dias = Math.round((Date.parse(s.slice(0, 10)) - Date.parse(agoraTxt().slice(0, 10))) / 864e5);
    return { dias, txt: `${SEMANA[d.getDay()]}, ${s.slice(8, 10)}/${s.slice(5, 7)}/${s.slice(0, 4)} às ${s.slice(11, 16)} (${dias <= 0 ? "HOJE" : dias === 1 ? "amanhã" : `faltam ${dias} dias`})` }; };
  function msgItem(r, tipo, k, tot, w) {
    const B = window.BRASIL, tm = temaDe(B, r[0]), f = quando(r[7]);
    const cab = tipo === "avir" ? "*🔜 VAI ABRIR · propostas ainda não começaram*" : `*🏆 PREMIADA · aberta agora*${tm ? ` · ⭐ nota ${tm[0]}/100` : ""}`;
    const pz = tipo === "avir" ? `🔓 *Abre ${quando(r[12]).txt}*\n📅 Propostas até ${f.txt}` : `📅 *Propostas até ${f.txt}*${f.dias <= 2 ? " ⚠️" : ""}`;
    return [`*📨 MENSAGEM ${k}/${tot} · 🔑 ${w.toUpperCase()}*`, cab, LINHA, `🏛️ *${r[1]}*`, `📍 ${r[2]}/${r[3]}`, "", `📝 *Objeto:* ${r[8]}${r[8].length >= 165 ? "… (resumo; texto completo no edital)" : ""}`, "", `💰 *Valor estimado:* ${val(r)}`]
      .concat(tm && tm[1] ? [`📦 *Volume lido no edital:* ${tm[1]}`] : [], [`⚖️ ${r[4]}`, `🖥️ Portal: ${r[9] || "NÃO LOCALIZADO"}`, pz, "", `🔗 Edital no PNCP: ${link(r[0])}`], tm && tm[2] ? [`🌐 Disputa: ${tm[2]}`] : []).join("\n");
  }
  function msgPrev(x, k, tot, w) {
    return [`*📨 MENSAGEM ${k}/${tot} · 🔑 ${w.toUpperCase()}*`, "*📋 PREVISTA · no plano de compras, ainda sem edital*", LINHA, `🏛️ *${x.orgao}*`, x.unidade ? `🏢 ${x.unidade}` : "", "",
      `📝 *Descrição:* ${x.nome}`, "", `💰 *Valor previsto:* ${mi(x.valor) || "não informado"}`, `🗓️ *Previsto para:* ${x.data || "não informado"} (PCA ${x.ano || ""})`, "", `🔗 Plano de compras: ${x.pca}`].join("\n");
  }
  function whats(c) {
    const n = Math.max(+$("kw-n").value, 10), so = $("kw-so").value, P = so === "avir" ? [] : c.prem.slice(0, n), A = so === "prem" ? [] : c.avir.slice(0, n), V = so === "prem" ? [] : c.prev.slice(0, n), tot = P.length + A.length + V.length;
    const capa = `*🔑 ${c.w.toUpperCase()} · ${ddmm(agoraTxt())}/${agoraTxt().slice(0, 4)}*\n${LINHA}\n🏆 *${c.prem.length} premiadas* (abertas agora)\n🔜 *${c.avir.length} vão abrir*\n📋 *${c.prev.length} previstas* no plano de compras\n\nFonte: PNCP · uma mensagem por licitação, separadas por ════. ⚠️ = encerra em até 2 dias.`;
    const T = c.prem.length + c.avir.length + c.prev.length;
    return [capa + (tot < T ? `\n\nAqui vão ${tot} de ${T} (as primeiras de cada grupo). Para mais, aumente "Por quadro".` : "")].concat(P.map((r, i) => msgItem(r, "prem", i + 1, T, c.w)), A.map((r, i) => msgItem(r, "avir", c.prem.length + i + 1, T, c.w)), V.map((x, i) => msgPrev(x, c.prem.length + c.avir.length + i + 1, T, c.w))).join(SEP);
  }

  $("kw-chips").addEventListener("click", (e) => { const b = e.target.closest("[data-kw]"); if (!b) return; const w = b.dataset.kw;
    sel = sel.includes(w) ? sel.filter((x) => x !== w) : sel.concat(w); salvar(); desenharSel(); render(); });
  const add = () => { const w = $("kw-input").value.trim(); if (!w) return; if (!extras.includes(w)) extras.push(w); if (!sel.includes(w)) sel.push(w); $("kw-input").value = ""; salvar(); desenharSel(); render(); };
  $("kw-add").addEventListener("click", add);
  $("kw-input").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); add(); } });
  $("kw-padrao").addEventListener("click", () => { sel = PAD.slice(); salvar(); desenharSel(); render(); });
  $("kw-limpar").addEventListener("click", () => { sel = []; salvar(); desenharSel(); render(); });
  ["kw-uf", "kw-reg", "kw-so", "kw-n", "kw-vmin"].forEach((id) => $(id).addEventListener("change", render));
  $("kw-grid").addEventListener("click", async (e) => {
    const m = e.target.closest("[data-kw-mais]"); if (m) { const w = m.dataset.kwMais; lim[w] = (lim[w] || +$("kw-n").value) + 20; render(); return; }
    const t = e.target.closest("[data-kw-tirar]"); if (t) { sel = sel.filter((x) => x !== t.dataset.kwTirar); salvar(); desenharSel(); render(); return; }
    const cp = e.target.closest("[data-kw-cp]"); if (cp) { const card = CARDS[+cp.closest(".kw-card").id.replace("kw-card-", "")]; if (!card) return;
      const lista = cp.dataset.tipo === "avir" ? card.avir : card.prem, pos = lista.findIndex((r) => r[0] === cp.dataset.kwCp); if (pos < 0) return;
      const tot = card.prem.length + card.avir.length + card.prev.length, k = (cp.dataset.tipo === "avir" ? card.prem.length : 0) + pos + 1;
      try { await navigator.clipboard.writeText(msgItem(lista[pos], cp.dataset.tipo, k, tot, card.w)); cp.textContent = "✓ copiada"; } catch (err) { cp.textContent = "não deu"; } return; }
    const c = e.target.closest("[data-kw-copiar]"); if (c) { const card = CARDS[+c.dataset.kwCopiar]; if (!card) return;
      try { await navigator.clipboard.writeText(whats(card)); c.textContent = "Copiado ✓"; } catch (err) { c.textContent = "Não deu para copiar aqui"; } }
  });
  $("kw-csv").addEventListener("click", () => { if (!CARDS.length) return;
    const q = (s) => `"${String(s ?? "").replace(/"/g, '""')}"`, L = [["palavra_chave", "grupo", "data", "orgao", "municipio", "uf", "modalidade", "valor", "objeto", "portal", "link"].join(";")];
    CARDS.forEach((c) => { c.prem.forEach((r) => L.push([c.w, "premiada (aberta)", r[7], r[1], r[2], r[3], r[4], r[5], r[8], r[9], link(r[0])].map(q).join(";")));
      c.avir.forEach((r) => L.push([c.w, "vai abrir", r[12], r[1], r[2], r[3], r[4], r[5], r[8], r[9], link(r[0])].map(q).join(";")));
      c.prev.forEach((x) => L.push([c.w, "prevista (PCA)", x.data, x.orgao, "", "", "", x.valor, x.nome, "", x.pca].map(q).join(";"))); });
    baixarArquivo("palavras-chave-premiadas-e-vao-abrir.csv", "﻿" + L.join("\n")); });
  document.addEventListener("brasil-pronto", () => { const B = window.BRASIL, ufs = [...new Set(B.registros.map((r) => r[3]))].sort();
    if ($("kw-uf").options.length <= 1) $("kw-uf").insertAdjacentHTML("beforeend", ufs.map((u) => `<option>${esc(u)}</option>`).join("")); desenharSel(); render(); });
  desenharSel();
  const abrir = () => { if (window.BRASIL) render(); else if (window.carregarBrasil) window.carregarBrasil(); };
  const io = "IntersectionObserver" in window ? new IntersectionObserver((es) => { if (es.some((x) => x.isIntersecting)) { io.disconnect(); abrir(); } }, { rootMargin: "400px" }) : null;
  if (io) io.observe($("kw-sec")); else abrir();
  document.querySelector('a[href="#kw-sec"]')?.addEventListener("click", abrir);
})();''')

# 2) navegação e seção
rep('''<a href="#br-sec">Brasil (todas)</a>''', '''<a href="#br-sec">Brasil (todas)</a><a href="#kw-sec">Por palavra-chave</a>''')
rep('''  <section class="panel" id="cal-sec" aria-labelledby="h-cal">''', '''  <section class="panel" id="kw-sec" aria-labelledby="h-kw">
    <h2 id="h-kw">Por palavra-chave — premiadas e as que vão abrir</h2>
    <p class="lede">Um quadro separado para cada palavra-chave. Em cada quadro: <b>🏆 premiadas</b> (abertas agora; primeiro as de melhor nota na busca do dia e maior valor) e <b>🔜 vão abrir</b> (edital publicado com propostas ainda não começadas, mais as previstas no plano de compras dos órgãos).</p>
    <details class="br-palavras kw-sel" open><summary><b>Escolher palavras-chave</b> <span id="kw-sel-resumo"></span></summary>
      <div id="kw-chips"></div>
      <div class="br-pal-nova"><input id="kw-input" type="text" placeholder="Criar palavra-chave (ex.: prontuário eletrônico)" aria-label="Nova palavra-chave"><button type="button" class="mais" id="kw-add">Adicionar quadro</button><button type="button" class="mais" id="kw-padrao">Voltar ao padrão</button><button type="button" class="mais" id="kw-limpar">Tirar todos</button></div>
    </details>
    <div class="kw-filtros">
      <label for="kw-reg">Região<select id="kw-reg"><option value="">Brasil todo</option><option value="N">Norte</option><option value="NE">Nordeste</option><option value="CO">Centro-Oeste</option><option value="SE">Sudeste</option><option value="S">Sul</option></select></label>
      <label for="kw-uf">UF<select id="kw-uf"><option value="">Todas</option></select></label>
      <label for="kw-so">Mostrar<select id="kw-so"><option value="">Premiadas e as que vão abrir</option><option value="prem">Só premiadas</option><option value="avir">Só as que vão abrir</option></select></label>
      <label for="kw-vmin">Valor mínimo<select id="kw-vmin"><option value="0">Qualquer</option><option value="100000">R$ 100 mil</option><option value="500000">R$ 500 mil</option><option value="1000000">R$ 1 mi</option><option value="5000000">R$ 5 mi</option></select></label>
      <label for="kw-n">Por quadro<select id="kw-n"><option>5</option><option selected>8</option><option>15</option><option>30</option></select></label>
      <button type="button" class="mais" id="kw-csv">Baixar planilha (CSV)</button>
    </div>
    <p class="conta" id="kw-conta">Carregando a lista do Brasil…</p>
    <nav class="kw-resumo" id="kw-resumo" aria-label="Ir para o quadro"></nav>
    <div class="kw-grid" id="kw-grid"></div>
  </section>
  <section class="panel" id="cal-sec" aria-labelledby="h-cal">''')

# 3) estilo
t = t.replace('''</style>''', '''.kw-sel { margin-top: 10px; }
.kw-filtros { display: flex; flex-wrap: wrap; gap: 10px; align-items: end; margin-top: 12px; }
.kw-filtros label { display: grid; gap: 3px; font-size: .8rem; color: var(--muted); }
.kw-resumo { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
.kw-resumo a { font-size: .8rem; color: var(--ink); background: var(--bg); border: 1px solid var(--line); border-radius: 999px; padding: 4px 10px; text-decoration: none; white-space: nowrap; }
.kw-resumo a:hover { border-color: var(--accent); }
.kw-grid { display: grid; gap: 14px; margin-top: 12px; }
.kw-card { background: var(--surface); border: 1px solid var(--line); border-top: 4px solid var(--accent); border-radius: 14px; padding: 12px 14px; min-width: 0; }
.kw-card header { display: flex; flex-wrap: wrap; gap: 8px 12px; align-items: center; border-bottom: 1px solid var(--line); padding-bottom: 8px; }
.kw-card h3 { margin: 0; font: 800 1.1rem var(--f-display); text-transform: uppercase; letter-spacing: .02em; }
.kw-cont { font-size: .82rem; color: var(--muted); flex: 1 1 auto; }
.kw-acoes { display: flex; gap: 6px; }
.kw-cols { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 16px; margin-top: 10px; }
.kw-cols.uma { grid-template-columns: minmax(0, 1fr); }
@media (max-width: 800px) { .kw-cols { grid-template-columns: minmax(0, 1fr); } }
.kw-cols h4 { margin: 0 0 4px; font-size: .9rem; }
.kw-cols h4 small { font-weight: 500; color: var(--muted); }
.kw-sub { margin: 10px 0 2px; font-size: .8rem; font-weight: 700; color: var(--off); }
.kw-lista { list-style: none; margin: 0; padding: 0; }
.kw-l { display: grid; grid-template-columns: 58px minmax(0, 1fr) auto; gap: 10px; align-items: center; padding: 7px 0; border-top: 1px dashed var(--line); }
.kw-d { display: grid; justify-items: center; background: var(--ok-bg); color: var(--ok); border-radius: 8px; padding: 3px 2px; line-height: 1.1; font-variant-numeric: tabular-nums; }
.kw-d b { font-size: .92rem; } .kw-d small { font-size: .62rem; text-transform: uppercase; letter-spacing: .04em; }
.kw-l.urg .kw-d { background: var(--bad-bg); color: var(--bad); }
.kw-l.avir .kw-d { background: var(--accent-soft); color: var(--accent); }
.kw-l.prev .kw-d { background: var(--off-bg); color: var(--off); }
.kw-t { min-width: 0; }
.kw-t a { display: block; font-weight: 700; color: var(--ink); text-decoration: none; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.kw-t a:hover { text-decoration: underline; color: var(--accent); }
.kw-t small { display: block; color: var(--muted); font-size: .78rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.kw-v { font-weight: 800; font-size: .86rem; text-align: right; white-space: nowrap; display: grid; justify-items: end; gap: 2px; }
.kw-vazio { color: var(--muted); font-size: .85rem; margin: 6px 0; }
.kw-cp { font: 600 .7rem var(--f-body); color: var(--accent); background: var(--bg); border: 1px solid var(--line); border-radius: 6px; padding: 2px 6px; cursor: pointer; }
.kw-cp:hover { border-color: var(--accent); }
.kw-card > .mais { margin-top: 8px; }
@media (max-width: 640px) { .kw-l { grid-template-columns: 54px minmax(0, 1fr); } .kw-v { grid-column: 2; justify-items: start; display: flex; gap: 8px; align-items: center; }
  .kw-t a { white-space: normal; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; } .kw-card h3 { font-size: 1rem; } }
</style>''', 1)
open(p, "w").write(t)
print("ok")
