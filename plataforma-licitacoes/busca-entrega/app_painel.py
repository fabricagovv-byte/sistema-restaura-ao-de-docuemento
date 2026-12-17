"""App do painel: uma página com três opções — 📅 Hoje, 📌 Amanhã e 🔎 Buscar.

    gerar(relevantes, abertas, meta, pasta, separar=False) -> caminho do painel.html

- relevantes: licitações nas nossas linhas (saída do 'filtrar'), com grupo, ⭐, métricas, fixo mensal e itens.
- abertas:    todas as licitações abertas da coleta (para "🌎 Tudo"), em formato compacto.
- separar=False grava tudo dentro do painel.html (abre com dois cliques, sem servidor).
  separar=True grava as abertas em todas.json ao lado (página mais leve; precisa ser servida por http).

Nada é inventado: valor sem informação aparece como "sigiloso / não informado".
"""
import html
import json
import os
import re

import regras as R

E = html.escape

CSS = """
:root{--bg:#f4f6f8;--card:#fff;--fg:#17202b;--mut:#5b6676;--line:#d9dfe6;--acc:#0b5cad;--acc2:#e7f0fb;--star:#9a6700;--warn:#b54708;--chip:#fff}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#10151c;--card:#18202a;--fg:#e4e9f0;--mut:#9aa6b5;--line:#2a3542;--acc:#6fb1ff;--acc2:#1b2a3c;--star:#f2c14e;--warn:#f0a060;--chip:#18202a;color-scheme:dark}}
:root[data-theme=dark]{--bg:#10151c;--card:#18202a;--fg:#e4e9f0;--mut:#9aa6b5;--line:#2a3542;--acc:#6fb1ff;--acc2:#1b2a3c;--star:#f2c14e;--warn:#f0a060;--chip:#18202a;color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
.w{max-width:1040px;margin:0 auto;padding-block:18px 60px;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px))}
h1{font-size:1.45rem;margin:0 0 2px;text-wrap:balance}
.mut{color:var(--mut);font-size:.86rem;margin:0}
a{color:var(--acc)}
.abas{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin:16px 0 10px}
.abas button{font:inherit;font-weight:700;font-size:1.02rem;padding:12px 6px;border-radius:12px;border:2px solid var(--acc);background:var(--card);color:var(--acc);cursor:pointer;min-width:0}
.abas button[aria-pressed=true]{background:var(--acc);color:var(--card)}
.abas small{display:block;font-weight:600;font-size:.78rem;opacity:.85}
.q{display:flex;gap:8px;margin:6px 0 8px}
.q input{flex:1;min-width:0;font:inherit;font-size:1rem;padding:11px 12px;border:1px solid var(--line);border-radius:10px;background:var(--card);color:var(--fg)}
.q select{font:inherit;padding:0 8px;border:1px solid var(--line);border-radius:10px;background:var(--card);color:var(--fg)}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0}
.chips button{font:inherit;font-size:.84rem;padding:4px 10px;border-radius:99px;border:1px solid var(--line);background:var(--chip);color:var(--fg);cursor:pointer}
.chips button[aria-pressed=true]{background:var(--acc);border-color:var(--acc);color:var(--card)}
.chips .rot{font-size:.78rem;font-weight:700;color:var(--mut);align-self:center;margin-right:2px}
.conta{margin:10px 0 4px;font-weight:600}
.dia{margin:18px 0 6px;font-size:1rem}
.card{background:var(--card);border:1px solid var(--line);border-left:4px solid var(--line);border-radius:10px;padding:12px 14px;margin:10px 0;min-width:0}
.card.sel{border-left-color:var(--acc)}
.card h3{margin:0;font-size:1rem;line-height:1.35;overflow-wrap:anywhere}
.hd{display:flex;gap:10px;align-items:flex-start}.hd>div{min-width:0}
.hr{background:var(--acc);color:var(--card);font-weight:700;border-radius:6px;padding:2px 7px;white-space:nowrap;font-variant-numeric:tabular-nums}
.obj{margin:6px 0;overflow-wrap:anywhere}
.tg{display:inline-block;font-size:.76rem;font-weight:700;padding:0 7px;border-radius:99px;background:var(--acc2);margin:2px 4px 2px 0}
.tg.st{color:var(--star)}
.lin{display:flex;flex-wrap:wrap;gap:4px 14px;align-items:center;font-size:.9rem}
.gd{font:inherit;font-size:.84rem;font-weight:700;padding:3px 10px;border-radius:99px;border:1.5px solid var(--acc);background:transparent;color:var(--acc);cursor:pointer}
.gd[aria-pressed=true]{background:var(--acc);color:var(--card)}
details{margin:6px 0;font-size:.88rem}summary{cursor:pointer;font-weight:600}
.tab{overflow-x:auto}table{border-collapse:collapse;width:100%;min-width:30rem;font-size:.84rem}
th,td{border-bottom:1px solid var(--line);padding:4px 6px;text-align:left;vertical-align:top}td.n{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
.mais{font:inherit;width:100%;padding:10px;border-radius:10px;border:1px solid var(--line);background:var(--card);color:var(--fg);cursor:pointer;margin-top:8px}
.aviso{background:var(--acc2);border-radius:8px;padding:8px 12px;font-size:.9rem}
@media (max-width:480px){.abas button{font-size:.95rem;padding:10px 4px}}
"""

JS = r"""
const $ = (s) => document.querySelector(s);
const REL = JSON.parse($("#d-rel").textContent);
const G = JSON.parse($("#d-grupos").textContent);
const META = JSON.parse($("#d-meta").textContent);
let TODAS = null;                       // carregada só quando precisa (🌎 Tudo)
const emb = $("#d-todas");
const norm = (t) => String(t || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const brl = (v) => v ? v.toLocaleString("pt-BR", { style: "currency", currency: "BRL" }) : "sigiloso / não informado";
const agoraBR = () => new Date(Date.now() - 3 * 3600e3).toISOString().slice(0, 16);   // horário de Brasília
const diaMais = (d, n) => { const t = new Date(d + "T12:00:00Z"); t.setUTCDate(t.getUTCDate() + n); return t.toISOString().slice(0, 10); };
const SEM = ["dom", "seg", "ter", "qua", "qui", "sex", "sáb"];
const fmtDia = (d) => `${SEM[new Date(d + "T12:00:00Z").getUTCDay()]}, ${d.slice(8, 10)}/${d.slice(5, 7)}/${d.slice(0, 4)}`;
const lp = (s) => "https://pncp.gov.br/app/editais/" + s;
REL.forEach((x) => { x.b = norm([x.mun, x.uf, x.org, x.obj, x.info, (x.k || []).join(" "), (x.m || []).join(" "), x.fm, x.mod, (x.it || []).map((i) => i[2]).join(" ")].join(" ")); });
const relPorS = new Map(REL.map((x) => [x.s, x]));

let salvos = new Set();
try { salvos = new Set(JSON.parse(localStorage.getItem("licit-guardadas") || "[]")); } catch (e) {}
const gravaSalvos = () => { try { localStorage.setItem("licit-guardadas", JSON.stringify([...salvos])); } catch (e) {} };

const est = { aba: "hoje", esc: "sel", f: "", q: "", uf: "", n: 150, escAuto: true };
const ABAS = { hoje: "📅 Hoje", amanha: "📌 Amanhã", buscar: "🔎 Buscar" };
const ESCOPO = [["sel", "⭐ Nossos interesses"], ["tic", "🖥️ Tecnologia (todas)"], ["tudo", "🌎 Tudo"]];
const FILTROS = [["", "Todos"], ["gd", "★ Guardadas"], ["fm", "💰 Fixo mensal"], ["upf", "🧮 UST / PF"], ...Object.entries(G)];

// busca: a expressão digitada é procurada INTEIRA (as palavras juntas, na ordem), sem acento, palavra completa e com plural
//   vírgula ou | = qualquer uma:  digitalização, indexação
//   +            = as duas:        software + manutenção
//   -palavra     = exclui:         digitalização -impressora
//   palavra*     = começo:         digitaliz*
const reEsc = (t) => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
function rePalavra(w) {
  const pre = w.endsWith("*"); if (pre) w = w.slice(0, -1);
  if (!w) return "";
  let p = reEsc(w);
  if (!pre) {
    if (/cao$/.test(w)) p = reEsc(w.slice(0, -3)) + "(cao|coes)";
    else if (/ao$/.test(w)) p = reEsc(w.slice(0, -2)) + "(ao|oes|aos|aes)";
    else if (/[aeiou]$/.test(w)) p += "s?";
    else if (/[rsz]$/.test(w)) p += "(es)?";
    else if (/l$/.test(w)) p = reEsc(w.slice(0, -1)) + "(l|is)";
    p += "(?![a-z0-9])";
  }
  return p;
}
function reFrase(f) {
  const ws = f.split(/[^a-z0-9*]+/).filter(Boolean);
  return ws.length ? new RegExp("(^|[^a-z0-9])" + ws.map(rePalavra).join("[^a-z0-9]+")) : null;
}
function compila(q) {
  let s = norm(q).replace(/["“”]/g, " ");
  const exc = [];
  s = s.replace(/(^|[\s,|+])-([^,|+]+)/g, (m, a, f) => { exc.push(f.trim()); return a; });
  const A = s.split(/[,|]/).map((a) => a.split("+").map((p) => reFrase(p.trim())).filter(Boolean)).filter((a) => a.length);
  const X = exc.map(reFrase).filter(Boolean);
  return (t) => (!A.length || A.some((rs) => rs.every((r) => r.test(t)))) && !X.some((r) => r.test(t));
}
let cacheQ = "", cacheF = null;
function casa(txt, q) {
  if (q !== cacheQ) { cacheQ = q; cacheF = compila(q); }
  return cacheF(txt);
}
// palavras prontas do nosso ramo (o botão põe a busca completa no campo)
const PALAVRAS = [
  ["📄 Digitalização", "digitalização, digitalizar, digitalizad*"],
  ["🔖 Indexação", "indexação, indexar"],
  ["🗂️ Gestão documental / GED", "gestão documental, gestão de documentos, gestão eletrônica de documentos, ged, arquivística, arquivístico, tratamento de acervo, organização de acervo, tratamento documental"],
  ["💻 Desenvolvimento de software", "desenvolvimento de software, desenvolvimento de sistema, desenvolvimento de aplicativo, desenvolvimento de aplicação, fábrica de software, desenvolvimento e manutenção de software, desenvolvimento e manutenção de sistema"],
  ["🛠️ Manutenção de software", "manutenção de software, manutenção de sistemas de informação, manutenção de sistema informatizado, manutenção evolutiva, manutenção adaptativa, manutenção perfectiva, manutenção + evolutiva, sustentação de software, sustentação de sistema"],
  ["🧮 UST", "ust, unidade de serviço técnico, unidade de serviço de tecnologia"],
  ["🧮 Ponto de função", "ponto de função"],
]
PALAVRAS.push(["⭐ Tudo do nosso ramo", PALAVRAS.map((p) => p[1]).join(", ")]);
const plural = (n, um, varios) => `${n.toLocaleString("pt-BR")} ${n === 1 ? um : varios}`;
function janela() {
  const hoje = agoraBR().slice(0, 10);
  if (est.aba === "hoje") return [hoje, hoje];
  if (est.aba === "amanha") return [diaMais(hoje, 1), diaMais(hoje, 1)];
  return ["", "9999"];
}
function base() {
  if (est.esc === "tudo") return TODAS || [];
  return est.esc === "sel" ? REL.filter((x) => x.sel) : REL;
}
function filtra(lista, ignorarF) {
  const [d0, d1] = janela(), ag = agoraBR(), f = ignorarF ? "" : est.f;
  return lista.filter((x) => x.fe > ag && x.fe.slice(0, 10) >= d0 && x.fe.slice(0, 10) <= d1
    && (!est.uf || x.uf === est.uf)
    && (!f || (f === "gd" ? salvos.has(x.s) : f === "fm" ? !!x.fm : f === "upf" ? (x.m || []).some((m) => m === "UST" || m === "PF") : x.g === f))
    && (!est.q || casa(x.b, est.q)));
}
function conta(aba) {                 // ⭐ do dia, sem a busca digitada
  const g = [est.aba, est.q, est.uf]; est.aba = aba; est.q = ""; est.uf = "";
  const n = filtra(REL.filter((x) => x.sel), true).length; [est.aba, est.q, est.uf] = g; return n;
}
async function carregaTodas() {
  if (TODAS) return;
  $("#lista").innerHTML = '<p class="aviso">Carregando todas as licitações abertas do Brasil…</p>';
  try {
    const arr = emb ? JSON.parse(emb.textContent) : await (await fetch("todas.json")).json();
    // [s, fe, uf, mun, org, obj (completo), v, mod, informação complementar, texto dos itens]
    TODAS = arr.map((a) => {
      const r = relPorS.get(a[0]);
      return r || { s: a[0], fe: a[1], uf: a[2], mun: a[3], org: a[4], obj: a[5], v: a[6], mod: a[7], info: a[8] || "", itx: a[9] || "", g: "", m: [],
        b: norm([a[2], a[3], a[4], a[5], a[7], a[8] || "", a[9] || ""].join(" ")) };
    });
  } catch (e) {
    TODAS = [];
    $("#lista").innerHTML = '<p class="aviso">Não consegui abrir todas.json. Se abriu o arquivo direto do computador, rode <code>python3 -m http.server</code> na pasta e abra pelo navegador.</p>';
  }
}
function cartao(x) {
  const g = G[x.g] || "", its = x.it || [];
  const tags = [x.sel ? '<span class="tg st">⭐ nosso interesse</span>' : "", g ? `<span class="tg">${esc(g)}</span>` : "",
    ...(x.m || []).map((m) => `<span class="tg">${esc(m)}</span>`), x.fm ? `<span class="tg">💰 ${esc(x.fm)}</span>` : ""].join("");
  const tab = its.length ? `<details><summary>Itens (${x.nit || its.length})</summary><div class="tab"><table><thead><tr><th>Qtd</th><th>Unid.</th><th>Descrição</th><th>Unitário</th><th>Total</th></tr></thead><tbody>${
    its.map((i) => `<tr><td class="n">${esc(i[0] ?? "")}</td><td>${esc(i[1] || "")}</td><td>${esc(i[2] || "")}</td><td class="n">${i[3] ? brl(i[3]) : "sigiloso"}</td><td class="n">${i[4] ? brl(i[4]) : "—"}</td></tr>`).join("")
  }</tbody></table></div>${(x.nit || 0) > its.length ? `<p class="mut">Mostrando ${its.length} de ${x.nit}. Todos estão no PNCP.</p>` : ""}</details>` : "";
  return `<article class="card${x.sel ? " sel" : ""}"><div class="hd"><span class="hr">${esc(x.fe.slice(11, 16))}</span><div><h3>${esc(x.mun)}/${esc(x.uf)}: ${esc(x.org)}</h3><div>${tags}</div></div></div>
  <p class="obj">${esc(x.obj)}</p>${x.info ? `<p class="mut">${esc(x.info)}</p>` : ""}${x.nota ? `<p class="mut">${esc(x.nota)}</p>` : ""}
  ${!its.length && x.itx ? `<details><summary>Itens</summary><p class="mut">${esc(x.itx)}</p></details>` : ""}
  <div class="lin"><b>${brl(x.v)}</b><span>${esc(x.mod || "")}</span><span>encerra ${esc(x.fe.slice(8, 10) + "/" + x.fe.slice(5, 7) + " " + x.fe.slice(11, 16))}</span></div>
  ${tab}<div class="lin"><a href="${esc(lp(x.s))}" target="_blank" rel="noopener">Ver no PNCP</a>${x.ld ? `<a href="${esc(x.ld)}" target="_blank" rel="noopener">Portal da disputa</a>` : ""}
  <button class="gd" data-gd="${esc(x.s)}" aria-pressed="${salvos.has(x.s)}">${salvos.has(x.s) ? "★ Guardada" : "☆ Guardar"}</button></div></article>`;
}
async function desenha() {
  if (est.esc === "tudo" || est.q) await carregaTodas();
  const hoje = agoraBR().slice(0, 10);
  $("#abas").innerHTML = Object.entries(ABAS).map(([k, n]) => `<button data-aba="${k}" aria-pressed="${est.aba === k}">${n}<small>${
    k === "hoje" ? fmtDia(hoje) + " · ⭐ " + conta("hoje") : k === "amanha" ? fmtDia(diaMais(hoje, 1)) + " · ⭐ " + conta("amanha") : "todas as datas"}</small></button>`).join("");
  const base1 = (k) => k === "tudo" ? (TODAS || []) : k === "sel" ? REL.filter((x) => x.sel) : REL;
  $("#escopo").innerHTML = '<span class="rot">Onde:</span>' + ESCOPO.map(([k, n]) => `<button data-esc="${k}" aria-pressed="${est.esc === k}">${n}${est.q ? " · " + filtra(base1(k), true).length.toLocaleString("pt-BR") : ""}</button>`).join("");
  $("#palavras").innerHTML = '<span class="rot">Palavras:</span>' + PALAVRAS.map(([n, q], i) => `<button data-pal="${i}" aria-pressed="${est.q === q}">${n}</button>`).join("");
  const b = base();
  $("#filtros").innerHTML = est.esc === "tudo" ? "" : '<span class="rot">Filtro:</span>' + FILTROS.map(([k, n]) => {
    const c = k === "" ? null : filtra(b.filter((x) => k === "gd" ? salvos.has(x.s) : k === "fm" ? !!x.fm : k === "upf" ? (x.m || []).some((m) => m === "UST" || m === "PF") : x.g === k), true).length;
    return c === 0 && k !== est.f ? "" : `<button data-f="${k}" aria-pressed="${est.f === k}">${n}${c === null ? "" : " " + c}</button>`;
  }).join("");
  const L = filtra(b).sort((a, c) => a.fe.slice(0, 10) !== c.fe.slice(0, 10) ? (a.fe < c.fe ? -1 : 1) : (!!c.sel - !!a.sel) || (a.fe < c.fe ? -1 : 1));
  const um = L.length === 1;
  const onde = { sel: "do nosso interesse (serviço, sem produto e sem locação)", tic: "de tecnologia e das nossas palavras-chave", tudo: (um ? "aberta" : "abertas") + " no Brasil (todas as áreas)" }[est.esc];
  $("#conta").textContent = `${plural(L.length, "licitação", "licitações")} ${onde}` + (est.aba === "buscar" ? "" : ` que ${um ? "encerra" : "encerram"} ${est.aba === "hoje" ? "hoje" : "amanhã"}`) + (est.q ? ` com “${est.q}”` : "");
  let html = "", dia = "";
  for (const x of L.slice(0, est.n)) {
    const d = x.fe.slice(0, 10);
    if (d !== dia && est.aba === "buscar") { html += `<h2 class="dia">${fmtDia(d)}</h2>`; dia = d; }
    html += cartao(x);
  }
  if (!L.length) html = `<p class="aviso">Nada encontrado aqui. ${est.esc !== "tudo" ? "Tente “🌎 Tudo”." : est.aba !== "buscar" ? "Tente “🔎 Buscar” (todas as datas)." : "Mude as palavras ou use palavra* para achar o começo."}</p>`;
  if (L.length > est.n) html += `<button class="mais" id="mais">Mostrar mais (${(L.length - est.n).toLocaleString("pt-BR")} restantes)</button>`;
  $("#lista").innerHTML = html;
}
document.addEventListener("click", (e) => {
  const t = e.target.closest("button"); if (!t) return;
  if (t.dataset.aba) { est.aba = t.dataset.aba; est.n = 150; if (location.hash !== "#" + est.aba) history.replaceState(null, "", "#" + est.aba); if (est.aba === "buscar") $("#q").focus(); }
  else if (t.dataset.esc) { est.esc = t.dataset.esc; est.escAuto = false; est.f = ""; est.n = 150; }
  else if (t.dataset.pal !== undefined) { const q = PALAVRAS[+t.dataset.pal][1]; est.q = est.q === q ? "" : q; $("#q").value = est.q; autoEscopo(); est.n = 150; }
  else if (t.dataset.f !== undefined) { est.f = t.dataset.f; est.n = 150; }
  else if (t.dataset.gd) { const k = t.dataset.gd; salvos.has(k) ? salvos.delete(k) : salvos.add(k); gravaSalvos(); }
  else if (t.id === "mais") est.n += 150;
  else return;
  desenha();
});
// com busca digitada, mostra 🌎 Tudo (todas as abertas), a não ser que a pessoa tenha escolhido onde buscar
function autoEscopo() { if (est.escAuto) { est.esc = est.q ? "tudo" : "sel"; est.f = ""; } }
let tq; $("#q").addEventListener("input", (e) => { clearTimeout(tq); tq = setTimeout(() => { est.q = e.target.value.trim(); autoEscopo(); est.n = 150; desenha(); }, 250); });
$("#uf").addEventListener("change", (e) => { est.uf = e.target.value; desenha(); });
const rota = () => { const h = location.hash.slice(1); if (ABAS[h]) est.aba = h; };
window.addEventListener("hashchange", () => { rota(); desenha(); });
$("#uf").innerHTML = '<option value="">Todas as UFs</option>' + META.ufs.map((u) => `<option>${u}</option>`).join("");
rota(); desenha();
"""


def _compacta_rel(x):
    its = x.get("it") or []
    return {"s": f"{x['cnpj']}/{x['ano']}/{x['seq']}", "g": x["g"], "sel": bool(x["sel"]), "fm": x.get("fm") or "", "m": x.get("m") or [],
            "k": x.get("k") or [], "mun": x["mun"], "uf": x["uf"], "org": x["org"], "obj": x["obj"][:1500], "info": (x.get("info") or "")[:300], "v": x.get("v"),
            "fe": x["fe"], "mod": x.get("mod") or "", "ld": x.get("ld") or "", "nota": x.get("nota") or "",
            "it": [[i[0], (i[1] or "").strip().lower(), (i[2] or "")[:160], i[3], i[4]] for i in its[:15]], "nit": len(its)}


# Só entram no texto de busca os itens que falam do nosso ramo (documentos, TI, software, métricas de serviço):
# assim a palavra é achada também dentro dos itens sem o arquivo de todas as abertas ficar pesado demais.
VOC_ITENS = re.compile(r"digitaliz|index|\bocr\b|document|arquiv|acervo|\bged\b|escane|software|sistema|aplicativ|aplicac|desenvolv|"
                       r"manutenc|sustentac|suporte|\bust\b|servicos? tecnic|ponto de func|pontos de func|\bdados\b|nuvem|cloud|hospedag|"
                       r"data ?center|servidor|\bbi\b|inteligencia|portal|\bsite\b|\bweb\b|treinament|capacitac|\bead\b|distancia|pesquisa|"
                       r"consultoria|tecnolog|informatic|\bti\b|\btic\b|seguranca da informac|licenc|subscri|locacao|outsourcing|"
                       r"implantac|migrac|integrac|gestao|plataforma|solucao|fabrica|sprint|horas? tecnic|mensal|perfil")


def _texto_itens(x):
    """Descrições dos itens do nosso ramo (sem repetir o objeto), para a busca achar a palavra também nos itens."""
    vistos, out, obj = set(), [], R.norm(x.get("obj") or "")
    for i in (x.get("it") or [])[:40]:
        d = " ".join(str(i[2] or "").split())[:140]
        k = R.norm(d)
        # a unidade não entra: há prefeituras que usam "UST" como unidade de pneu, poda, decoração...
        if d and k not in vistos and k not in obj and VOC_ITENS.search(k):
            vistos.add(k)
            out.append(d)
        if sum(len(o) for o in out) > 700:
            break
    return " · ".join(out)[:800]


def _compacta_aberta(x):
    return [f"{x['cnpj']}/{x['ano']}/{x['seq']}", x["fe"], x["uf"], x["mun"], (x["org"] or "")[:70], (x["obj"] or "")[:1500],
            x.get("v"), (x.get("mod") or "").replace("Pregão - ", "Pregão "), (x.get("info") or "")[:300], _texto_itens(x)]


def _json(obj):
    # U+FFFD (caractere já corrompido na origem) vai escapado, para o arquivo não parecer texto quebrado
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("\ufffd", "\\ufffd")


def _json_seguro(obj):
    return _json(obj).replace("</", "<\\/")


def gerar(relevantes, abertas, meta, pasta, separar=False, nome="painel.html", voltar=False):
    rel = [_compacta_rel(x) for x in relevantes]
    todas = [_compacta_aberta(x) for x in abertas]
    ufs = sorted({x["uf"] for x in abertas if x.get("uf")})
    meta = {"quando": meta.get("quando", ""), "rotulo": meta.get("rotulo", ""), "abertas": len(abertas), "rel": len(rel), "sel": sum(1 for x in rel if x["sel"]), "ufs": ufs}
    if separar:
        with open(os.path.join(pasta, "todas.json"), "w", encoding="utf-8") as fh:
            fh.write(_json(todas))
        bloco_todas = ""
    else:
        bloco_todas = f'<script type="application/json" id="d-todas">{_json_seguro(todas)}</script>'
    volta = ('<p><button onclick="history.back()" style="font:inherit;font-size:.86rem;padding:4px 12px;border-radius:99px;'
             'border:1px solid var(--line);background:var(--card);color:var(--fg);cursor:pointer">← voltar ao painel</button></p>') if voltar else ""
    q = meta["quando"]
    # "rotulo" (opcional) diz em palavras quando cada parte foi conferida, quando a base junta mais de uma coleta
    quando = meta.get("rotulo") or (f"{q[8:10]}/{q[5:7]}/{q[0:4]} às {q[11:16]}" if len(q) >= 16 else q)
    mil = lambda n: f"{n:,}".replace(",", ".")
    pagina = f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><title>Licitações: hoje, amanhã e busca</title>
<style>{CSS}</style></head><body><div class="w">
{volta}<h1>Licitações: hoje, amanhã e busca</h1>
<p class="mut">Busca completa no PNCP em {E(quando)}: {mil(meta['abertas'])} licitações abertas lidas, {mil(meta['rel'])} de tecnologia e das nossas palavras-chave, {mil(meta['sel'])} ⭐ do nosso interesse (serviço, sem produto e sem locação).</p>
<nav class="abas" id="abas" aria-label="Opções"></nav>
<div class="q"><input id="q" type="search" placeholder="Buscar: indexação, ponto de função, manutenção de software" aria-label="Buscar"><select id="uf" aria-label="UF"></select></div>
<p class="mut">Busca a expressão inteira (sem acento, com plural), no objeto completo, na informação complementar e nos itens. Vírgula = qualquer uma · + = as duas · -palavra = exclui · palavra* = começo da palavra.</p>
<div class="chips" id="palavras"></div><div class="chips" id="escopo"></div><div class="chips" id="filtros"></div>
<p class="conta" id="conta" aria-live="polite"></p><div id="lista"></div>
<p class="mut" style="margin-top:24px">Fonte: API pública do PNCP (pncp.gov.br). “Guardar” fica salvo só neste navegador.</p>
</div>
<script type="application/json" id="d-rel">{_json_seguro(rel)}</script>
<script type="application/json" id="d-grupos">{_json_seguro(R.GRUPOS)}</script>
<script type="application/json" id="d-meta">{_json_seguro(meta)}</script>
{bloco_todas}<script>{JS}</script></body></html>"""
    p = os.path.join(pasta, nome)
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(pagina)
    return p
