import json, collections, math
exec(open('a2.py').read().split("for k in ['win','survit']")[0])
trig=lambda r: bool((r['e2_agent'] or {}).get('decisions_declenchees'))
COMP=("end","win","survit","tick","steps","tuiles_hist","tuiles_finales","rang","part_territoire")
brk={s for s in seeds if (C[s]['e2_agent'].get('ajoutees') or {}).get('ALLY_BREAK_pression')}
ident={s for s in seeds if all(C[s][k]==T[s][k] for k in COMP)}
print('break games',len(brk),'identical&trig',len([s for s in ident if trig(T[s])]),'trig no-break',len([s for s in seeds if trig(T[s]) and s not in brk]),'trig no-break identical',len([s for s in seeds if trig(T[s]) and s not in brk and s in ident]),'break identical',len(brk&ident))
print('ledger ALLY_BREAK C', collections.Counter({k:sum(C[s]['ledger'].get('ALLY_BREAK',{}).get(k,0) for s in seeds) for k in ['selectionnees_ledger','executees','acceptees','rejetees_ou_sans_effet','efficaces']}))
for nm,sub in [('20',lambda s:C[s]['bots']==20),('100',lambda s:C[s]['bots']==100),('break',lambda s:s in brk),('trig-nobreak',lambda s:trig(T[s]) and s not in brk),('untrig',lambda s:not trig(T[s])),('break20',lambda s:s in brk and C[s]['bots']==20),('break100',lambda s:s in brk and C[s]['bots']==100)]:
    print(nm,'win',tab('win',sub)); print(nm,'surv',tab('survit',sub))
# continuous: part_territoire, rang on paired
import statistics
d=[T[s]['part_territoire']-C[s]['part_territoire'] for s in seeds]
print('part_territoire diff mean',statistics.mean(d),'sd',statistics.stdev(d),'se',statistics.stdev(d)/math.sqrt(len(d)))
d=[C[s]['rang']-T[s]['rang'] for s in seeds]; print('rank improvement mean',statistics.mean(d),'se',statistics.stdev(d)/math.sqrt(len(d)))
# number of breaks per game vs win
print('breaks distrib',collections.Counter(min(C[s]['e2_agent']['ajoutees'].get('ALLY_BREAK_pression',0),10) for s in brk))
