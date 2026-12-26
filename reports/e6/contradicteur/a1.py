import json, collections, math, sys
D='/home/user/openfront-super-intelligence/reports/e6/'
def load(f):
    out=[]; bad=0
    for i,l in enumerate(open(D+f)):
        if not l.strip(): continue
        try: out.append(json.loads(l))
        except Exception as e: bad+=1; print('BADLINE',f,i,l[:80])
    return out,bad
A={}
for arm in ['complet','sans_rupture']:
    R,bad=load(arm+'.json.partial.jsonl')
    seeds=[r['spec']['_seed'] for r in R]
    c=collections.Counter(seeds)
    print(arm,'lines',len(R),'bad',bad,'unique',len(c),'dups',[s for s,n in c.items() if n>1],'errors',sum('error' in r for r in R))
    plan={f"bg{98000000+k:08d}" for k in range(1,1081)}
    print(' missing',sorted(plan-set(c))[:5],'extra',sorted(set(c)-plan)[:5])
    # map/bots per seed vs plan
    badspec=[r['spec']['_seed'] for r in R if not(r['spec']['map']=='NorthAmerica' and r['spec']['bots']==(20 if int(r['spec']['_seed'][2:])-98000000<=540 else 100) and r['spec']['difficulty']=='Medium' and r['spec'].get('overtime') is True)]
    print(' badspec',len(badspec),badspec[:3])
    badcfg=[r['spec']['_seed'] for r in R if (r['integrite']['cfg_moteur']['map'],r['integrite']['cfg_moteur']['bots'])!=(r['spec']['map'],r['spec']['bots']) or r['integrite']['graine_moteur']!=r['spec']['_seed']]
    print(' cfg mismatch',len(badcfg))
    print(' agents',collections.Counter(r['e2'].get('agent_demande') for r in R))
    print(' integ agent',collections.Counter(r['integrite']['agent'] for r in R))
    print(' code',collections.Counter(json.dumps(r['integrite']['code'],sort_keys=True) for r in R))
    print(' horizon',collections.Counter(r['integrite']['horizon'] for r in R), 'session',collections.Counter(json.dumps(r['integrite']['session']) for r in R))
    print(' profil',collections.Counter((r['integrite']['profil']['obs'],r['integrite']['profil']['fracs'],r['integrite']['profil']['spawnfeat'],r['integrite']['profil']['n_players']) for r in R))
    print(' perf',collections.Counter(json.dumps(r['integrite']['profil']['perf'],sort_keys=True) for r in R).most_common(3).__len__())
    print(' end',collections.Counter(r['end'] for r in R))
    print(' lignes_illisibles',sum(r['e2']['lignes_illisibles'] for r in R),'invalid_exec',sum(r['invalid_exec'] for r in R),'maskviol',sum(r['mask_viol_param'] for r in R))
    print(' spawn_identique false',sum(not r['integrite']['spawn_identique'] for r in R))
    A[arm]={r['spec']['_seed']:r for r in R}
json.dump({k:{s:{kk:r.get(kk) for kk in ['win','survit','end','tick','steps','rang','part_territoire','tuiles_finales','tuiles_hist','spawn','e2_agent','ledger','secondes']}|{'bots':r['spec']['bots'],'e2':{k2:r['e2'].get(k2) for k2 in ['mirv_sur_agent','mirv_sur_agent_tuiles_retirees','mirv_sur_agent_interceptees','n_evenements']}} for s,r in v.items()} for k,v in A.items()},open('slim.json','w'))
