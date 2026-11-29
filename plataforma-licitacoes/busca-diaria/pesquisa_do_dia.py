"""Pesquisa nacional do app (formato licitacoes-ti-abertas.json) refeita com as buscas do dia (temas) + o que da pesquisa
anterior ainda está com prazo aberto. Só entra licitação com encerramento depois de agora.
Uso: python3 pesq_hoje.py pesquisa_anterior.json dir_dia saida.json"""
import json, re, sys
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

ant, D, out = sys.argv[1:4]
agora = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=3); AG = agora.strftime("%Y-%m-%dT%H:%M")
AREA = {"ust": "UST e ponto de função", "mensal": "Fixo mensal de TI", "documental": "Gestão documental", "consultoria": "Consultoria em TI", "servicos": "Serviços de TIC"}
lista, vistos, exam = [], set(), 0
for tema, area in AREA.items():
    try:
        U = json.load(open(f"{D}/{tema}/ultima.json"))
    except (OSError, ValueError):
        continue
    exam = max(exam, U.get("examinados") or 0)  # cada tema examina a mesma lista do dia
    for e in U["licitacoes"]:
        fim = (e.get("encerramento") or "")[:16]
        c = e["numero_controle_pncp"]
        if not fim or fim <= AG or c in vistos:
            continue
        vistos.add(c)
        vol = dict(e.get("vol") or {})
        for k in ("ust", "pf"):
            if e.get(f"{k}_doc") and not vol.get(k):
                vol[k] = e[f"{k}_doc"]
        for k in list(vol):
            if k.endswith("_doc"):
                vol.setdefault(k[:-4], vol.pop(k))
        v = e.get("valor")
        x = dict(e)
        x.update({"area": area, "vol": vol, "ust_citada": bool(vol.get("ust")) or tema == "ust" and "ust" in (e.get("objeto") or "").lower(),
                  "mensal_tec": tema == "mensal", "mensal_valor": e.get("mensal"), "meses": e.get("meses"), "mensal": bool(e.get("mensal")) or tema == "mensal",
                  "valor_suspeito": bool(v and v >= 2e9), "plataforma": e.get("plataforma") or (urlparse(e.get("link_origem") or "").hostname or ""),
                  "orgao_nome": e.get("orgao_nome") or "", "nota": e.get("nota") or 0})
        lista.append(x)
novas = len(lista)
P = json.load(open(ant))
for e in P["lista"]:
    fim = (e.get("encerramento") or "")[:16]
    if fim and fim > AG and e["numero_controle_pncp"] not in vistos:
        vistos.add(e["numero_controle_pncp"]); lista.append(e)
lista.sort(key=lambda e: -(e.get("nota") or 0))
res = dict(P["resumo"]); res.update({"examinados": max(exam, res.get("examinados", 0)), "abertos_confirmados": len(lista),
                                     "com_ust": sum(1 for e in lista if (e.get("vol") or {}).get("ust")), "com_pf": sum(1 for e in lista if (e.get("vol") or {}).get("pf"))})
json.dump({"resumo": res, "verificado_em_txt": f"{agora:%d/%m/%Y às %H:%M} (Brasília)", "lista": lista}, open(out, "w"), ensure_ascii=False)
print(f"{len(lista)} abertas ({novas} das buscas de hoje + {len(lista) - novas} da pesquisa anterior ainda no prazo)")
