import json,math,collections
D=json.load(open('/tmp/contra_e5/compact.json'));C,P=D['ctrl'],D['pression']
def binp(k,n):
    from math import comb
    pk=[comb(n,i)/2**n for i in range(n+1)]
    t=pk[k]; return min(1,sum(p for p in pk if p<=t*(1+1e-7)))
def wilson(x,n,z=1.959964):
    p=x/n;d=1+z*z/n;c=p+z*z/(2*n);r=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n));return (c-r)/d,(c+r)/d
def newcombe(a,b,c,d):  # a=both1 b=arm only c=ctrl only d=both0 ; Newcombe 1998 method 10
    n=a+b+c+d;p1=(a+b)/n;p2=(a+c)/n;l1,u1=wilson(a+b,n);l2,u2=wilson(a+c,n)
    A=(a+b)*(c+d)*(a+c)*(b+d);B=a*d-b*c
    if B>n/2: C_=B-n/2
    elif B>=0: C_=0
    else: C_=B
    phi=C_/math.sqrt(A) if A>0 else 0
    D_=p1-p2
    dl=math.sqrt((p1-l1)**2-2*phi*(p1-l1)*(u2-p2)+(u2-p2)**2)
    du=math.sqrt((u1-p1)**2-2*phi*(u1-p1)*(p2-l2)+(p2-l2)**2)
    return round(100*D_,2),round(100*(D_-dl),2),round(100*(D_+du),2)
def mc(key,sub=None):
    S=[s for s in C if (sub is None or sub(s))]
    t=collections.Counter((P[s][key],C[s][key]) for s in S)
    a,b,c,d=t[(True,True)],t[(True,False)],t[(False,True)],t[(False,False)]
    return dict(n=len(S),n11=a,bras_seul=b,temoin_seul=c,n00=d,p=binp(b,b+c),ic=newcombe(a,b,c,d))
w=mc('win');s=mc('surv');print('WIN',w);print('SURV',s)
ps=sorted([w['p'],s['p']]);print('holm',[min(1,ps[0]*2),max(min(1,ps[0]*2),ps[1])])
trig=lambda s:(C[s]['trig'] or 0)>0 or (P[s]['trig'] or 0)>0
print('trig diff between arms',sum(1 for s in C if bool(C[s]['trig'])!=bool(P[s]['trig'])))
for name,f in [('20',lambda s:C[s]['bots']==20),('100',lambda s:C[s]['bots']==100),('trig',trig),('nontrig',lambda s:not trig(s))]:
    print(name,'WIN',mc('win',f),'SURV',mc('surv',f))
nt=[s for s in C if not trig(s)]
print('nontrig n',len(nt),'identical (end,part,steps,tick)',sum(1 for s in nt if all(C[s][k]==P[s][k] for k in ['end','part','steps','tick','rang'])))
print('trig identical end/tick',sum(1 for s in C if trig(s) and C[s]['tick']==P[s]['tick'] and C[s]['end']==P[s]['end']))
# 2x2x2
t=collections.Counter(((P[s]['win'],P[s]['surv']),(C[s]['win'],C[s]['surv'])) for s in C)
for k,v in sorted(t.items(),key=str): print(k,v)
print('end transitions',collections.Counter((C[s]['end'],P[s]['end']) for s in C))
