"""Some do app tudo o que já passou: licitações com prazo de proposta encerrado não aparecem nas listas
(continuam acessíveis só para o CRM, se você tiver salvo)."""
import sys
p = sys.argv[1]; t = open(p).read()
def rep(a, b):
    global t
    assert t.count(a) == 1, a[:70]; t = t.replace(a, b)
rep('''  let r = itens.filter((x) => (estado.cat === "todas" ||''', '''  const agoraV = new Date();
  let r = itens.filter((x) => (!x.enc || new Date(x.enc) > agoraV) && (estado.cat === "todas" ||''')
rep('''    for (const [id, o, uf, m, obj, v, enc, mod, n, ctl, orig, plat, c, ms] of JSON.parse(txt)) {
''', '''    const agoraV = new Date();
    for (const [id, o, uf, m, obj, v, enc, mod, n, ctl, orig, plat, c, ms] of JSON.parse(txt)) {
      if (enc && new Date(enc) <= agoraV) continue;  // já passou
''')
open(p, "w").write(t); print("ok")
t = open(p).read()
a = '''  const itens = window.itensTodos.filter(tipoOk);
  itens.forEach((x) => x.c.forEach((c) => (contagem[c] = (contagem[c] || 0) + 1)));'''
assert t.count(a) == 1
t = t.replace(a, '''  const agoraV = new Date(), itens = window.itensTodos.filter((x) => tipoOk(x) && (!x.enc || new Date(x.enc) > agoraV));
  itens.forEach((x) => x.c.forEach((c) => (contagem[c] = (contagem[c] || 0) + 1)));''')
open(p, "w").write(t); print("ok chips")
