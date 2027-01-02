"""Mesure hors ligne (aucune partie jouee) citee par docs/PREREGISTRATION_S4.md : ou it6 met sa probabilite d apparition, 54 graines du bloc 88 M (deja consomme par S3).
Usage : PATH=$PWD/tools/node24/node_modules/.bin:$PATH .venv/bin/python ops/s4/apparition_hors_ligne.py   -> reports/s4/apparition_hors_ligne.json"""
import os,sys,json,math,statistics as st,collections
for k,v in {"OFSI_OBS":"v3","OFSI_FRACS":"fine","OFSI_SPAWNFEAT":"share"}.items(): os.environ[k]=v
import pathlib; R=str(pathlib.Path(__file__).resolve().parents[2]); sys.path.insert(0,R)
import numpy as np, torch; torch.set_num_threads(1)
from ofsi.rl2 import e1_spawn_offline as E, spawn_decode as D, space as S
from ofsi.rl2.env2 import Session
m=E.Model(R+"/runs/_snap/spawn_it6_last.pt"); s=Session(20,2550); rows=[]
k0={g["spec"]["_seed"]:g["integrite"]["spawn_acceptee"]["tile"] for p in range(18) for g in json.load(open(f"{R}/reports/s3/bruts/s3_K0_p{p:02d}.json"))["parties"]}
try:
  for i in range(1,271,5):
    sd=f"bg{88000000+i:08d}"; b=20 if i<=135 else 100
    o=s.start({"map":"NorthAmerica","bots":b,"difficulty":"Medium","overtime":True},sd); c=s.cur[2]["spawn"]; o0=S.OFF["spawn"][0]
    v=np.asarray(o["ptr_mask"][S.T["SPAWN"],o0:o0+len(c)],bool); sc=D.neural_spawn_scores(m,o); q=E.ckpt_metrics(sc,c,v,D.spawn_u(sd),D.spawn_u(sd,D.SALT_SAMPLE))
    rows.append((c[q["argmax"]][3]==k0[sd],q["masse_ex_aequo"],q["entropie_norm_ex_aequo"],q["n_ex_aequo"],q["p_max"]))
finally: s.close()
out={"n":len(rows),"argmax_egal_K0":sum(r[0] for r in rows)}
for j,n in ((1,"masse_ex_aequo"),(2,"entropie_norm_ex_aequo"),(3,"n_ex_aequo"),(4,"p_max")): x=[r[j] for r in rows]; out[n]={"min":min(x),"mediane":st.median(x),"max":max(x)}
open(R+"/reports/s4/apparition_hors_ligne.json","w").write(json.dumps(out,indent=1)); print(json.dumps(out))
