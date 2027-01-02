import sys;sys.path.insert(0,'/tmp/claude-0/s/731809206086/scratchpad/contra_it7')
from lib import *
a,b=load('ref'),load('new'); J=[json.load(open(f'reports/it7/ecart_prof_it{i}.json'))['episodes'] for i in(6,7)]
A,Bb=[(np.array([e['ep'] for e in j]),np.array([e['bots'] for e in j]),np.array([e['nll'] for e in j]),np.array([e['n'] for e in j],float)) for j in J]
print('json',mean(A),mean(Bb),rap(A,Bb),'n ep',[(int((x[1]==s).sum())) for x in(A,Bb) for s in(20,100)])
ka,kb=draw(a),draw(b)
for D,k,X in((a,ka,A),(b,kb,Bb)):
    Y=agg(D,k,D['nll']); print('repro',(Y[0]==X[0]).all(),(Y[3]==X[3]).all(),abs(Y[2]-X[2]).max())
fa,fb=agg(a,a['ok'],a['nll']),agg(b,b['ok'],b['nll'])
print('TOUTES decisions',a['ok'].sum(),b['ok'].sum(),mean(fa),mean(fb),rap(fa,fb),'pool',mean(fb,'pool')/mean(fa,'pool'),'par ep',rap(fa,fb,'ep'))
print('json par ep',rap(A,Bb,'ep'),'pool',mean(Bb,'pool')/mean(A,'pool'))
for s in(20,100):
    f=lambda X:X[2][X[1]==s].sum()/X[3][X[1]==s].sum(); print('bots',s,'json',f(A),f(Bb),f(Bb)/f(A),'full',f(fa),f(fb),f(fb)/f(fa))
r=[mean(agg(b,draw(b,s),b['nll']))/mean(agg(a,draw(a,s),a['nll'])) for s in range(1,201)]
print('200 tirages: moy',np.mean(r),'sd',np.std(r),'min/max',min(r),max(r),'part>=1.10',np.mean(np.array(r)>=1.1))
def loo(X,Y,nm,full):
    out=[]
    for w,(Z,D) in enumerate(((X,a),(Y,b))):
        for u in Z[0]:
            k=Z[0]!=u; z=tuple(c[k] for c in Z); q=mean(Y)/mean(z) if w==0 else mean(z)/mean(X); out.append((round(q,4),int(u)))
    out.sort(); print(nm,'LOO episode',out[:4],out[-4:],'part<1.10',np.mean([o[0]<1.1 for o in out]))
    out=[]
    for w,Z in enumerate((X,Y)):
        for t in np.unique(Z[0]//100000):
            k=Z[0]//100000!=t; z=tuple(c[k] for c in Z); out.append((round(mean(Y)/mean(z) if w==0 else mean(z)/mean(X),4),int(t)))
    out.sort(); print(nm,'LOO tache',out)
loo(A,Bb,'json',0); loo(fa,fb,'full',1)
for X,nm in((fa,'ref'),(fb,'new')): 
    o=np.argsort(-X[2]/X[3])[:6]; print(nm,'ep extremes',[(int(X[0][i]),int(X[1][i]),round(X[2][i]/X[3][i],2),int(X[3][i])) for i in o],'mediane',np.median(X[2]/X[3]))
