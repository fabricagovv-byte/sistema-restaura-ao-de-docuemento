import json, re, unicodedata, statistics, collections, sys
S = sys.argv[1]
nm = lambda s: unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
R = json.load(open(S + "/contratos.json"))
FORA = re.compile(r"impress|outsourcing|reprograf|copiadora|multifuncion|desenvolvimento e manutencao de sistemas|consultoria, desenvolvimento|manutencao dos sistemas|solucao de tecnologia da informacao e comunicacao|desktops?|notebooks?|computadores|incorporadora")
for r in R:
    o = nm(r["obj"])
    r["g"] = None if FORA.search(o) else ("micro" if "microfilm" in o else "digi" if "digitaliz" in o else None)
R = [r for r in R if r["g"]]
out = {}
for g in ("micro", "digi"):
    L = [r for r in R if r["g"] == g and r["v"] > 0]; vs = sorted(r["v"] for r in L)
    F = collections.defaultdict(lambda: [0, 0.0, set()])
    for r in L: f = F[(r["forn"], r["cnpj"])]; f[0] += 1; f[1] += r["v"]; f[2].add(r["uf"])
    out[g] = {"n": len(L), "total": sum(vs), "mediana": statistics.median(vs), "max": max(vs), "n_forn": len(F),
              "faixas": [[k, sum(1 for v in vs if a <= v < b)] for k, a, b in [("até R$ 50 mil", 0, 5e4), ("R$ 50–200 mil", 5e4, 2e5), ("R$ 200 mil–1 mi", 2e5, 1e6), ("R$ 1–5 mi", 1e6, 5e6), ("acima de R$ 5 mi", 5e6, 1e15)]],
              "anos": sorted(collections.Counter(r["ass"][:4] for r in L if r["ass"]).items()), "ufs": collections.Counter(r["uf"] for r in L).most_common(10),
              "esferas": collections.Counter(r["esfera"] for r in L).most_common(),
              "fornecedores": [[f, c, n, round(s, 2), sorted(u)] for (f, c), (n, s, u) in sorted(F.items(), key=lambda x: -x[1][1])[:20]],
              "maiores": sorted(L, key=lambda r: -r["v"])[:12]}
json.dump(out, open(S + "/mercado.json", "w"), ensure_ascii=False)
for g, o in out.items():
    print(f"\n== {g}: {o['n']} ct · R$ {o['total']/1e6:.1f} mi · mediana R$ {o['mediana']/1e3:.0f} mil · {o['n_forn']} forn · {o['faixas']} · {o['anos']}\n UFs {o['ufs'][:8]} · {o['esferas']}")
    for f in o["fornecedores"][:12]: print(f"  {f[0][:48]} | {f[2]} ct | R$ {f[3]/1e6:.2f} mi | {','.join(f[4][:6])}")
    for r in o["maiores"][:6]: print(f"  > R$ {r['v']/1e6:.2f} mi | {r['org'][:38]}/{r['uf']} | {r['forn'][:32]} | {r['ass'][:7]} | {r['obj'][:80]}")
