"""Empresas de software de uma cidade que já têm contrato público no PNCP (concorrentes / parceiros de consórcio).
1) busca contratos do foco no PNCP (UF escolhida e Brasil), 2) lê o fornecedor de cada contrato, 3) consulta o CNPJ
(brasilapi.com.br, dados públicos da Receita) e fica com as empresas sediadas (matriz ou filial) na cidade.
Uso: python3 empresas_por_cidade.py SAIDA_DIR "BELO HORIZONTE" MG"""
import csv, json, os, re, subprocess, sys, time, unicodedata, urllib.request
from concurrent.futures import ThreadPoolExecutor

OUT, CIDADE, UF = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(OUT, exist_ok=True)
nm = lambda s: unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().upper().strip()  # noqa: E731
TERMOS = ["desenvolvimento de software", "fabrica de software", "sustentacao de sistemas", "manutencao de sistemas", "unidade de servico tecnico",
          "ponto de funcao", "gestao documental", "digitalizacao", "locacao de software", "sistema de gestao", "licenca de uso de software", "service desk"]


def buscar(args):
    t, uf = args
    cmd = ["pncp", "search", t, "--tipo", "contrato", "--status", "todos", "--limit", "400", "--ndjson", "-q"] + (["--uf", uf] if uf else [])
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300).stdout
    except Exception:  # noqa: BLE001
        return []
    return [json.loads(x) for x in r.splitlines() if x.strip().startswith("{")]


def get(u, tent=3, pausa=2):
    for i in range(tent):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=40) as f:
                return json.load(f)
        except Exception:  # noqa: BLE001
            time.sleep(pausa * (i + 1))


C = {}
for lista in ThreadPoolExecutor(8).map(buscar, [(t, UF) for t in TERMOS] + [(t, "") for t in TERMOS[:6]]):
    for e in lista:
        C[e["numero_controle_pncp"]] = e
print(f"{len(C)} contratos encontrados; lendo fornecedores…", flush=True)


def forn(e):
    d = get(f"https://pncp.gov.br/api/pncp/v1/orgaos/{e['orgao_cnpj']}/contratos/{e['ano']}/{e['numero_sequencial']}") or {}
    return e, d


F = {}
for e, d in ThreadPoolExecutor(10).map(forn, C.values()):
    ni = re.sub(r"\D", "", d.get("niFornecedor") or "")
    if len(ni) != 14:
        continue
    f = F.setdefault(ni, {"cnpj": ni, "nome": d.get("nomeRazaoSocialFornecedor"), "contratos": []})
    f["contratos"].append([e.get("orgao_nome"), e.get("uf"), d.get("valorGlobal") or 0, (d.get("dataVigenciaInicio") or "")[:10], " ".join((d.get("objetoContrato") or "").split())[:160],
                           f"https://pncp.gov.br/app/contratos/{e['orgao_cnpj']}/{e['ano']}/{e['numero_sequencial']}"])
print(f"{len(F)} fornecedores com CNPJ; consultando cadastro…", flush=True)
R = []
for i, (ni, f) in enumerate(F.items()):
    d = get(f"https://brasilapi.com.br/api/cnpj/v1/{ni}", tent=4, pausa=5) or {}
    time.sleep(0.4)
    if not d.get("razao_social"):
        continue
    if nm(d.get("municipio")) != nm(CIDADE) or (d.get("uf") or "").upper() != UF.upper():
        continue
    tel = " / ".join(x for x in [d.get("ddd_telefone_1"), d.get("ddd_telefone_2")] if x)
    R.append({"empresa": d.get("razao_social"), "fantasia": d.get("nome_fantasia") or "", "cnpj": ni, "tipo": d.get("descricao_identificador_matriz_filial"),
              "situacao": d.get("descricao_situacao_cadastral"), "porte": d.get("porte") or "", "capital": d.get("capital_social") or 0, "abertura": d.get("data_inicio_atividade"),
              "cnae": d.get("cnae_fiscal_descricao"), "telefone": tel, "email": d.get("email") or "",
              "endereco": f"{d.get('descricao_tipo_de_logradouro') or ''} {d.get('logradouro') or ''}, {d.get('numero') or ''} {d.get('complemento') or ''} - {d.get('bairro') or ''}, CEP {d.get('cep') or ''}".strip(),
              "socios": "; ".join(f"{s.get('nome_socio')} ({s.get('qualificacao_socio')})" for s in (d.get("qsa") or [])[:6]),
              "n_contratos": len(f["contratos"]), "soma_contratos": sum(c[2] for c in f["contratos"]), "contratos": f["contratos"]})
R.sort(key=lambda r: -r["soma_contratos"])
json.dump(R, open(os.path.join(OUT, "empresas.json"), "w"), ensure_ascii=False, indent=1)
with open(os.path.join(OUT, "empresas.csv"), "w", newline="") as o:
    w = csv.writer(o, delimiter=";")
    w.writerow(["Empresa", "Nome fantasia", "CNPJ", "Matriz/Filial", "Situação", "Porte", "Capital social", "Abertura", "Atividade", "Telefone", "E-mail", "Endereço", "Sócios/diretores",
                "Nº contratos achados", "Soma dos contratos (R$)", "Maior contrato (órgão / objeto / link)"])
    for r in R:
        c = max(r["contratos"], key=lambda c: c[2])
        w.writerow([r["empresa"], r["fantasia"], r["cnpj"], r["tipo"], r["situacao"], r["porte"], r["capital"], r["abertura"], r["cnae"], r["telefone"], r["email"], r["endereco"], r["socios"],
                    r["n_contratos"], f"{r['soma_contratos']:.2f}", f"{c[0]}/{c[1]} — {c[4]} — {c[5]}"])
print(f"{len(R)} empresas sediadas em {CIDADE}/{UF}")
