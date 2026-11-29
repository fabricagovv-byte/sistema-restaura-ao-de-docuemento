import json,re,unicodedata,glob,sys
from datetime import datetime,timedelta,timezone
D=sys.argv[1]
nm=lambda s:" ".join(re.sub(r"[^a-z0-9 ]"," ",unicodedata.normalize("NFKD",s or "").encode("ascii","ignore").decode().lower()).split())
ag=(datetime.now(timezone.utc)-timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M")
OBJ=re.compile(r"\bbrita|\bareia|pedra|\bpo de|cascalh|agregad|pedrisco|rachao|bica corrida|saibro|construcao|\bcimento\b|bloquete|intertravad|meio fio|calcament|artefatos|pre ?moldad|aterro|picarra|laterita|revestimento primario|cascalhament|manutencao (de |das |dos )?(vias|estradas|predios|ruas|pontes|bueiros)|estradas? vicinai|materiais (diversos|para (manutencao|obras|reparos|pequenos))|infraestrutura urbana|pavimenta|tapa buraco|drenagem")
FORA=re.compile(r"odontolog|endodont|execucao de obra|contratacao de empresa (especializada )?(de|em|para) (engenharia|execucao|construcao|obra|reforma|prestacao)|^construcao d|reforma d|equipamentos para ensaio|locacao|servicos? de (engenharia|pavimentacao|recapeamento)|execucao de (servicos|pavimentacao|recapeamento|drenagem)|mao de obra|area de|elaboracao de projeto")
T={r[0]:r for r in json.load(open(f"{D}/todas.json"))["registros"]}
c={k:r for k,r in T.items() if r[7] and r[7]>ag and OBJ.search(nm(r[8])) and not FORA.search(nm(r[8]))}
for f in glob.glob(f"{D}/brita/br/*.ndjson"):
    for l in open(f):
        try: k=json.loads(l)["numero_controle_pncp"]
        except Exception: continue
        r=T.get(k)
        if r and r[7]>ag and OBJ.search(nm(r[8])) and not FORA.search(nm(r[8])): c[k]=r
json.dump(list(c.values()),open(f"{D}/brita/brasil_cand2.json","w"),ensure_ascii=False); print(len(c),"candidatas brita")
