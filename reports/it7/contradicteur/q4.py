import sys;sys.path.insert(0,'/tmp/claude-0/s/731809206086/scratchpad/contra_it7')
from lib import *; import glob
a,b=load('ref'),load('new'); W=120800006; U=S.T['UPGRADE'];uo,sz=S.OFF['upgrade']
for g,D in(('ref',a),('new',b)):
    d,ss=G[g]; r=[]
    for s in ss:
        Z=[np.load(f) for f in sorted(glob.glob(f'{P}{d}/shard_{s}_*.npz'))]
        ep,st,x,xp,ty,bk,src=[np.concatenate([z[k] for z in Z]) for k in('ep','step','x_types','x_ptrs','types','bank','src')]
        lv=bk[:,uo:uo+sz,5]*5; mx=lv.max(1)
        for e in np.unique(ep):
            k=ep==e; r.append((round(float(mx[k].max())),int(e),int((x[k]==U).sum()),int((ty[k]==U).sum())))
            if e==W: kk=k&(st>=1000); j=lv[kk].argmax(1); print('W: niveaux au pas ~1000',lv[kk][0].round().tolist(),'types',bk[kk][0,uo:uo+sz,:5].argmax(1).tolist()); xx=xp[k][x[k]==U]-uo; print('W: cibles upgrade executees',np.unique(xx,return_counts=True)); 
            if e==W: 
                for t0 in range(700,1048,50): q=k&(st==t0); print('   pas',t0,'niveau max',mx[q].round())
        SM=S.T['BUILD_SAM Launcher']; D.setdefault('xsam',[]).append((x==SM).any(1)); D.setdefault('srcs',[]).append(src[:,0]); D.setdefault('xal',[]).append((x==S.T['ALLY_REQUEST']).any(1)); D.setdefault('lvmax',[]).append(mx)
    for q in('xsam','srcs','xal','lvmax'): D[q]=np.concatenate(D[q])
    r.sort(reverse=True); print(g,'niveau max par episode, upgrades executees, etiquettes',r[:8],'part decisions executees par eleve',D['srcs'].mean())
    s=(D['types']==S.T['BUILD_SAM Launcher']).any(1); print(' SAM etiquettes',s.sum(),'executees meme decision',(s&D['xsam']).sum(),'SAM executes',D['xsam'].sum())
    # longueur des series d'etiquettes SAM consecutives
    i=np.flatnonzero(s); new=np.r_[True,(np.diff(i)>1)|(np.diff(D['ep'][i])!=0)]; L=np.diff(np.r_[np.flatnonzero(new),len(i)]); print(' series SAM',len(L),'moy',L.mean().round(2),'max',L.max(),'part des etiquettes dans series>=5',L[L>=5].sum()/L.sum())
    first=np.zeros(len(s),bool); first[i[new]]=True; h=(D['types']==S.T['BUILD_SAM Launcher']); nl=(D['nt']*h).sum(1); print(' nll type SAM: 1re de la serie',nl[first].mean(),'suivantes',nl[s&~first].mean())
SM=S.T['BUILD_SAM Launcher']
f=lambda D,k=None:agg(D,D['ok'] if k is None else k,D['nll'])
for nm,ex in(('sans decisions a etiquette UPGRADE',U),('sans SAM',SM)):
    print(nm,rap(*[f(D,D['ok']&~(D['types']==ex).any(1)) for D in(a,b)]))
print('sans UPGRADE ni SAM',rap(*[f(D,D['ok']&~np.isin(D['types'],[U,SM]).any(1)) for D in(a,b)]))
print('decisions ou un niveau >15 vu:',[(D['lvmax']>15).sum() for D in(a,b)],[len(np.unique(D['ep'][D['lvmax']>15])) for D in(a,b)],'rap hors',rap(*[f(D,D['ok']&~(D['lvmax']>15)) for D in(a,b)]))
# bootstrap par tache
g=np.random.default_rng(3); q=[]
def T(D): 
    X=f(D); ts=np.unique(X[0]//100000); return np.array([[ [X[2][(X[0]//100000==t)&(X[1]==s)].sum(),X[3][(X[0]//100000==t)&(X[1]==s)].sum()] for s in(20,100)] for t in ts])
A,B=T(a),T(b)
def m(X): z=X.sum(0); return (z[:,0]/z[:,1]).mean()
q=[m(B[g.integers(0,8,8)])/m(A[g.integers(0,7,7)]) for _ in range(5000)]; print('bootstrap par tache',np.percentile(q,[2.5,97.5]).round(3)); print('par tache',[round(m(x[None]),3) for x in A],[round(m(x[None]),3) for x in B])
for nm,g_ in(('300 av mort',lambda D:D['ok']&D['dead']&(D['left']<=300)),('dead',lambda D:D['ok']&D['dead'])):
    for x,y,n in(('nt','et','type'),('np','ep_','cible'),('nf','ef','frac')): print(nm,n,[(round(mean(agg(D,g_(D),D[x].sum(1))),3),round(mean(agg(D,g_(D),D[y].sum(1))),3)) for D in(a,b)])
    print(nm,'rapport',rap(*[f(D,g_(D)) for D in(a,b)]))
for s in(20,100): print(s,'morts',[(len(np.unique(D['ep'][D['dead']&(D['bots']==s)])),len(np.unique(D['ep'][D['bots']==s]))) for D in(a,b)])
print('part de la hausse portee par etats de parties mortes', [ (D['nll'][D['ok']&D['dead']].sum()/D['nll'][D['ok']].sum()).round(3) for D in(a,b)])
