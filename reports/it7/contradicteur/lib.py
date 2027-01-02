import numpy as np,json
from ofsi.rl2 import space as S
P='/tmp/claude-0/s/731809206086/scratchpad/'
G={'ref':('heldout',range(944,951)),'new':('it7',range(1201,1209))}
def load(g):
    L=[];d,ss=G[g]
    for s in ss:
        z=dict(np.load(f'{P}contra_it7/sc_{s}.npz')); n=len(z['step']); M={e['ep']:e for e in json.load(open(f'{P}{d}/meta_{s}.json'))['episodes']}; e=[M[int(x)] for x in z['ep']]
        z['bots']=np.array([x['bots'] for x in e]); z['end']=np.array([x['end'] for x in e]); z['len']=np.array([x['steps'] for x in e]); z['task']=np.full(n,s); L.append(z)
    D={k:np.concatenate([z[k] for z in L]) for k in L[0]}; D['nll']=(D['nt']+D['np']+D['nf']).sum(1).astype(float); D['ent']=(D['et']+D['ep_']+D['ef']).sum(1).astype(float); D['dead']=D['end']=='dead'; D['left']=D['len']-D['step']; D['ok']=D['step']>0
    return D
def draw(D,seed=0,n=4000):
    r=np.random.default_rng(seed);k=np.zeros(len(D['ep']),bool)
    for s in np.unique(D['task']): i=np.flatnonzero((D['task']==s)&D['ok']); k[r.permutation(i)[:n]]=True
    return k
def agg(D,k,v):
    u,i=np.unique(D['ep'][k],return_inverse=True); b=np.zeros(len(u),int); b[i]=D['bots'][k]; return u,b,np.bincount(i,weights=np.asarray(v,float)[k]),np.bincount(i).astype(float)
def mean(A,mode='strat'):
    u,b,x,n=A
    if mode=='pool':return x.sum()/n.sum()
    f=(lambda m:(x[m]/n[m]).mean()) if mode=='ep' else (lambda m:x[m].sum()/n[m].sum())
    return (f(b==20)+f(b==100))/2
def boot(A,B=4000,seed=1,cl=None,mode='strat'):
    u,b,x,n=A;g=np.random.default_rng(seed);t=0
    for s in(20,100):
        m=np.flatnonzero(b==s); i=m[g.integers(0,len(m),(B,len(m)))]; t=t+((x[i]/n[i]).mean(1) if mode=='ep' else x[i].sum(1)/n[i].sum(1))/2
    return t
def rap(a,b,mode='strat'):
    q=boot(b,mode=mode,seed=2)/boot(a,mode=mode,seed=1); return [round(float(z),3) for z in(mean(b,mode)/mean(a,mode),*np.percentile(q,[2.5,97.5]),(q>=1.1).mean())]
