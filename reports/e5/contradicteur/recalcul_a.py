import json,collections,math
def load(f):
    rows=[];bad=0
    for l in open(f):
        try: rows.append(json.loads(l))
        except: bad+=1
    return rows,bad
D={}
for a in ['ctrl','pression']:
    rows,bad=load(f'reports/e5/{a}.json.partial.jsonl')
    seeds=[r['spec']['_seed'] for r in rows]
    c=collections.Counter(seeds)
    print(a,len(rows),'bad',bad,'dups',sum(v>1 for v in c.values()),'errors',sum(1 for r in rows if r.get('error') or r.get('erreur')))
    nums=sorted(int(s[2:]) for s in c)
    print(' range',nums[0],nums[-1], 'missing',set(range(97000001,97001081))-set(nums))
    print(' end',collections.Counter(r['end'] for r in rows))
    print(' heads',collections.Counter(r['integrite']['code']['git_head'] for r in rows).most_common())
    print(' dirty',collections.Counter(r['integrite']['code']['git_dirty'] for r in rows), 'adapt',collections.Counter(r['integrite']['code']['adapter_sha256'] for r in rows),'eng',collections.Counter(r['integrite']['code']['engine_commit'] for r in rows))
    print(' horizon',collections.Counter(r['integrite']['horizon'] for r in rows),'agent',collections.Counter(r['integrite']['agent'] for r in rows))
    print(' profil',collections.Counter(json.dumps({k:v for k,v in r['integrite']['profil'].items() if k!='env_ofsi'},sort_keys=True) for r in rows).most_common(3))
    print(' win vs end', collections.Counter((r['end'],r['win'],r['survit']) for r in rows))
    D[a]={r['spec']['_seed']:r for r in rows}
json.dump({a:{s:{'win':r['win'],'surv':r['survit'],'bots':r['spec']['bots'],'end':r['end'],'part':r['part_territoire'],'steps':r['steps'],'tick':r['tick'],'trig':r['e2_agent'].get('decisions_declenchees'),'aj':r['e2_agent'].get('ajoutees'),'rang':r['rang']} for s,r in D[a].items()} for a in D},open('/tmp/contra_e5/compact.json','w'))
