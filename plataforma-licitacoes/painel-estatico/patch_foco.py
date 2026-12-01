"""App 'só o meu foco': filtro 🆕 Novas (publicadas nos últimos 7 dias), que passa a ser a vista inicial."""
import sys

p = sys.argv[1]
t = open(p).read()


def rep(a, b):
    global t
    assert t.count(a) == 1, a[:70]
    t = t.replace(a, b)


rep('const estado = { adv: { ...ADV0 }, cat: "foco", uf: "",', 'const NOVAS_DESDE = new Date(Date.now() - 7 * 864e5 - 3 * 3600e3).toISOString().slice(0, 16);\nconst estado = { adv: { ...ADV0 }, cat: "novas", uf: "",')
rep('  const chips = [["foco", "Seu foco", fmt(nFoco)],', '  const chips = [["novas", "🆕 Novas (7 dias)", fmt(itens.filter((x) => (x.pub || "") >= NOVAS_DESDE).length)], ["foco", "Seu foco", fmt(nFoco)],')
rep('(estado.cat === "todas" || (estado.cat === "seg"', '(estado.cat === "todas" || estado.cat === "novas" && (x.pub || "") >= NOVAS_DESDE || estado.cat !== "novas" && (estado.cat === "seg"')
t = t.replace("licitações com prazo aberto no Brasil (${fmt(nAvir)} ainda vão abrir as propostas), de todos os assuntos", "licitações do seu foco com prazo aberto (${fmt(nAvir)} ainda vão abrir as propostas)")
# a condição antiga termina com o fechamento do parêntese do (estado.cat === "seg" ...); o novo ramo "estado.cat !== 'novas' &&" usa o mesmo fechamento
open(p, "w").write(t)
print("ok")
