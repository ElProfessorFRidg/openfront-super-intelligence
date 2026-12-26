# Diagnostic descriptif de survie D2 (hors calcul) : python3 ops/d2/diag_survie.py
import json, statistics as st, collections as C
A={p['spec']['_seed']:p for p in json.load(open('benchmarks/d2_it4_n1080.json'))['parties']}
B={p['spec']['_seed']:p for p in json.load(open('benchmarks/d2_v5_n1080.json'))['parties']}
q=lambda xs:[round(st.quantiles(xs,n=4)[i]) for i in range(3)] if len(xs)>3 else xs
for nm,D in (('it4',A),('v5',B)):
  dead=[p for p in D.values() if p['end']=='dead']
  print(nm,'morts',len(dead),'| pas a la mort q1/med/q3',q([p['steps'] for p in dead]),'| morts <=150 pas',sum(p['steps']<=150 for p in dead),'| <=400',sum(p['steps']<=400 for p in dead))
  print('   tuiles_max med morts',st.median([p['tuiles_max_observees'] for p in dead]),' | tuiles_max med tous',st.median([p['tuiles_max_observees'] for p in D.values()]))
  print('   ledger keys',list(next(iter(D.values()))['ledger'].keys()))
pairs=[s for s in A if not A[s]['survit'] and B[s]['survit']]
print('paires v5 survit / it4 meurt:',len(pairs))
sp=sum(A[s]['spawn'].get('x')==B[s]['spawn'].get('x') and A[s]['spawn'].get('y')==B[s]['spawn'].get('y') for s in pairs); print('  meme spawn',sp)
print('  masse spawn it4 med',round(st.median([A[s]['spawn']['masse'] for s in pairs]),3),'v5',round(st.median([B[s]['spawn']['masse'] for s in pairs]),3))
print('  pas mort it4 q',q([A[s]['steps'] for s in pairs]))
ft=C.Counter(); 
for s in pairs:
  t=A[s]['fin_trace']; ft[json.dumps(t[-1])[:120] if t else 'none']+=1
import json, statistics as st, collections as C
A={p['spec']['_seed']:p for p in json.load(open('benchmarks/d2_it4_n1080.json'))['parties']}
B={p['spec']['_seed']:p for p in json.load(open('benchmarks/d2_v5_n1080.json'))['parties']}
for nm,D in (('it4',A),('v5',B)):
  n=C.Counter(); g=C.Counter(); continue
  for p in D.values():
    for k,v in (p.get('ledger') or {}).items(): n[k]+=v.get('executees',0); g[k]+=1
  print(nm, {k:(g[k], round(n[k]/len(D),1)) for k in sorted(g)})
pairs=[s for s in A if not A[s]['survit'] and B[s]['survit']]
def last(p): t=p['fin_trace'] or [{}]; return t
inc=C.Counter(); 
for s in pairs:
  t=A[s]['fin_trace'] or []
  inc['attaque_recue_dans_trace' if any(e.get('inc_n',0)>0 for e in t) else 'aucune_attaque_recue_tracee']+=1
print('it4 morts (350 paires) :',dict(inc))
tr=[A[s]['fin_trace'][0] for s in pairs if A[s]['fin_trace']]
print('debut de trace (≈14 dern. pas) : troupes/max med', round(st.median([e['troops']/max(1,e['maxTroops']) for e in tr]),2), '| or med', st.median([e.get('gold',0) for e in tr]), '| unites', C.Counter(k for e in tr for k in (e.get('units') or {})).most_common(6))
print('max tuiles avant mort it4 med',st.median([A[s]['tuiles_max_observees'] for s in pairs]),' | v5 meme graine (survit) med tuiles fin',st.median([B[s]['tuiles_finales'] for s in pairs]))
for cell in (20,100):
  ps=[s for s in pairs if A[s]['spec']['bots']==cell]; print('cellule',cell,'paires',len(ps))
# rupture d'alliance et mort
br=lambda p:(p.get('ledger') or {}).get('ALLY_BREAK',{}).get('executees',0)>0
for nm,D in (('it4',A),):
  w=[p for p in D.values() if br(p)]; wo=[p for p in D.values() if not br(p)]
  print('it4 parties avec ALLY_BREAK',len(w),'survie',round(sum(p['survit'] for p in w)/len(w),3),'| sans',len(wo),'survie',round(sum(p['survit'] for p in wo)/len(wo),3))
cities=lambda p:(p.get('ledger') or {}).get('BUILD_City',{}).get('executees',0)
print('villes med it4',st.median([cities(p) for p in A.values()]),'v5',st.median([cities(p) for p in B.values()]))
