import sys;sys.path.insert(0,'/tmp/claude-0/s/731809206086/scratchpad/contra_it7')
from lib import *; import glob
a,b=load('ref'),load('new'); W=120800006
Z=[np.load(f) for f in sorted(glob.glob(P+'it7/shard_1208_*.npz'))]; D={k:np.concatenate([z[k] for z in Z]) for k in('ep','step','types','ptrs','x_types','x_ptrs','bank','ptr_mask','reward','self')}
k=np.flatnonzero(D['ep']==W); uo,sz=S.OFF['upgrade']; U=S.T['UPGRADE']
for i in k[[700,800,850,880,900,950,1000,1040]]:
    pm=np.unpackbits(D['ptr_mask'][i])[:S.NT*S.NB].reshape(S.NT,S.NB)[U][uo:uo+sz]; print('step',D['step'][i],'legal',np.flatnonzero(pm),'prof',[(S.TYPES[t],p-uo if t==U else p) for t,p in zip(D['types'][i],D['ptrs'][i])],'execute',[(S.TYPES[t],p-uo if t==U else p) for t,p in zip(D['x_types'][i],D['x_ptrs'][i])])
    for j in np.flatnonzero(pm)[:6]: print('    ',j,D['bank'][i][uo+j].round(3).tolist())
E_=lambda d,x:sum(((D[d][k]==S.T[x]).any(1)))
print('emis par eleve / prof',{t:(int(E_('x_types',t)),int(E_('types',t))) for t in S.TYPES if E_('x_types',t)+E_('types',t)})
for D,n in((a,'ref'),(b,'new')):
    u=(D['types']==U); v=D['np'][u]; print(n,'UPGRADE ordres',u.sum(),'nll cible med/moy',np.median(v),v.mean(),'episodes avec',len(np.unique(D['ep'][u.any(1)])),'ordres hors W',(u.any(1)&(D['ep']!=W)).sum(), 'decisions nll>15:',(D['nll']>15).sum(),{int(e):int(((D['ep']==e)&(D['nll']>15)).sum()) for e in np.unique(D['ep'][D['nll']>15])})
print('--- robustesse a un plafond de la surprise par decision')
for c in(3,5,8,10,15,20,1e9): print(c,rap(agg(a,a['ok'],np.minimum(a['nll'],c)),agg(b,b['ok'],np.minimum(b['nll'],c))), 'tirage fige',round(mean(agg(b,draw(b),np.minimum(b['nll'],c)))/mean(agg(a,draw(a),np.minimum(a['nll'],c))),3))
print('--- exces nll-ent, sous-populations (sans W et avec), diff new-ref IC')
for nm,g in(('tout',lambda D:D['ok']),('300 av mort',lambda D:D['ok']&D['dead']&(D['left']<=300)),('dead',lambda D:D['ok']&D['dead']),('100 av mort',lambda D:D['ok']&D['dead']&(D['left']<=100)),('non dead',lambda D:D['ok']&~D['dead'])):
  for w in(0,1):
    A,B=[agg(D,g(D)&((D['ep']!=W)|(w==0)),D['nll']-D['ent']) for D in(a,b)]; q=boot(B,seed=2)-boot(A,seed=1); A2,B2=[agg(D,g(D)&((D['ep']!=W)|(w==0)),D['ent']) for D in(a,b)]
    print(nm,'sansW' if w else 'avec',f'{mean(A):+.3f}->{mean(B):+.3f}  diff IC',np.percentile(q,[2.5,97.5]).round(3),'ent',round(mean(A2),3),round(mean(B2),3), 'n ep par strate',[(X[1]==s).sum() for X in(A,B) for s in(20,100)])
    if nm=='300 av mort' and w==0:
        r=[]
        for t in range(1,S.NT):
            f=lambda D,q:mean(agg(D,g(D),(q*(D['types']==t)).sum(1))); n=lambda D:f(D,D['nt']+D['np']+D['nf']); e=lambda D:f(D,D['et']+D['ep_']+D['ef']); r.append((n(b)-n(a),S.TYPES[t],round(n(a),3),round(n(b),3),'ent',round(e(a),3),round(e(b),3)))
        print([x for x in sorted(r,reverse=True) if abs(x[0])>.01])
# SAM
s=S.T['BUILD_SAM Launcher']
for D,n in((a,'ref'),(b,'new')):
    h=(D['types']==s); i=h.any(1)&D['ok']; print(n,'SAM ordres',i.sum(),'nll type',D['nt'][h].mean(),'cible',D['np'][h].mean(),'ent cible',D['ep_'][h].mean(),'nleg',D['nleg'][h].mean()); u,c=np.unique(D['ep'][i],return_counts=True); print('   episodes',len(u),'top',sorted(c)[::-1][:6], 'nll SAM par episode top',sorted([(round(float((D['nt']+D['np'])[(D['ep']==e)[:,None]&h].sum()),0),int(e)) for e in u],reverse=True)[:5], 'par issue',{x:int((i&(D['end']==x)).sum()) for x in np.unique(D['end'])})
