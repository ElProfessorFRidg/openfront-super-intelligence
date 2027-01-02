import json, collections, math
from fractions import Fraction
S=json.load(open('slim.json')); C=S['complet']; T=S['sans_rupture']
seeds=sorted(C)
def exact(b,c):
    n=b+c
    if n==0: return 1.0
    return min(1.0, float(Fraction(2*sum(math.comb(n,i) for i in range(min(b,c)+1)),2**n)))
def wilson(x,n,z=1.959963984540054):
    p=x/n; d=1+z*z/n; c=p+z*z/(2*n); h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n)); return (c-h)/d,(c+h)/d
def newc(a,b,c,d):
    n=a+b+c+d; p1=(a+b)/n; p2=(a+c)/n; l1,u1=wilson(a+b,n); l2,u2=wilson(a+c,n)
    num=a*d-b*c; den=(a+b)*(c+d)*(a+c)*(b+d)
    if num>0: num=max(num-n/2,0)
    phi=num/math.sqrt(den) if den else 0
    th=p1-p2
    lo=th-math.sqrt((p1-l1)**2-2*phi*(p1-l1)*(u2-p2)+(u2-p2)**2)
    hi=th+math.sqrt((u1-p1)**2-2*phi*(u1-p1)*(p2-l2)+(p2-l2)**2)
    return lo,hi
def tab(key,sub=None):
    a=b=c=d=0
    for s in seeds:
        if sub and not sub(s): continue
        x=bool(T[s][key]); y=bool(C[s][key])
        if x and y: a+=1
        elif x: b+=1
        elif y: c+=1
        else: d+=1
    n=a+b+c+d; lo,hi=newc(a,b,c,d)
    return dict(n=n,n11=a,bras_seul=b,temoin_seul=c,n00=d,diff=round(100*(b-c)/n,2),ci=(round(100*lo,2),round(100*hi,2)),p=exact(b,c))
for k in ['win','survit']: print(k,tab(k))
# survit consistency
for nm,A in (('C',C),('T',T)):
    print(nm,'survit vs end!=dead mismatches',sum(bool(A[s]['survit'])!=(A[s]['end']!='dead') for s in seeds),'win vs end==win',sum(bool(A[s]['win'])!=(A[s]['end']=='win') for s in seeds))
trig=lambda r: bool((r['e2_agent'] or {}).get('decisions_declenchees'))
print('trig C',sum(trig(C[s]) for s in seeds),'T',sum(trig(T[s]) for s in seeds),'differ',sum(trig(C[s])!=trig(T[s]) for s in seeds))
COMP=("end","win","survit","tick","steps","tuiles_hist","tuiles_finales","rang","part_territoire")
un=[s for s in seeds if not trig(T[s])]
print('untrig',len(un),'identical',sum(all(C[s][k]==T[s][k] for k in COMP) for s in un))
print('spawn identical all',sum(C[s]['spawn']==T[s]['spawn'] for s in seeds))
tr=[s for s in seeds if trig(T[s])]
print('trig identical outcomes (all COMP)',sum(all(C[s][k]==T[s][k] for k in COMP) for s in tr), 'same first trig decision',sum(C[s]['e2_agent']['premiere_decision_declenchee']==T[s]['e2_agent']['premiere_decision_declenchee'] for s in tr))
# ajoutees
for nm,A in (('C',C),('T',T)):
    agg=collections.Counter(); games=collections.Counter()
    for s in seeds:
        for k,v in (A[s]['e2_agent'].get('ajoutees') or {}).items(): agg[k]+=v; games[k]+=bool(v)
    print(nm,'ajoutees',dict(agg),'games',dict(games))
    agg=collections.Counter()
    for s in seeds:
        for k,v in (A[s]['e2_agent'].get('retirees') or {}).items(): agg[k]+=v
    print(nm,'retirees',dict(agg))
    print(nm,'ledger keys', collections.Counter(k for s in seeds for k in A[s]['ledger']))
