"""Decomposition independante : types/pointeurs/fractions, nll et entropie conditionnelle, TOUTES les decisions."""
import sys,glob,json,time,numpy as np,torch
import torch.nn.functional as F
from ofsi.rl2 import space as S, ckpt as C
torch.set_num_threads(2)
O='/tmp/claude-0/s/731809206086/scratchpad/'
d,seed=sys.argv[1],sys.argv[2]
m=C.build_model(C.load('runs/_snap/spawn_it6_last.pt','cpu'),'cpu').eval()
keys="self players units atts bank grid pmask umask amask bmask type_mask ptr_mask types ptrs params ep step win ret".split()
fs=sorted(glob.glob(f'{O}{d}/shard_{seed}_*.npz'))
Z=[np.load(f) for f in fs]; D={k:np.concatenate([z[k] for z in Z]) for k in keys}
N=len(D['step']); R={k:[] for k in('nt','np','nf','et','ep_','ef','nleg','logp')}
stride=1; I=np.arange(N); t0=time.time(); NEG=-1e9
ub=lambda a,n:torch.from_numpy(np.unpackbits(a.reshape(len(a),-1),axis=1)[:,:n].astype(bool))
for j in range(0,N,128):
    i=I[j:j+128]; B=len(i); o={k:torch.from_numpy(D[k][i].astype(np.float32)) for k in keys[:6]}
    for k,n in(('pmask',S.N_PLAYERS),('umask',S.N_UNITS),('amask',S.N_ATT),('bmask',S.NB),('type_mask',S.NT)):o[k]=ub(D[k][i],n)
    o['ptr_mask']=ub(D['ptr_mask'][i],S.NT*S.NB).reshape(B,S.NT,S.NB)
    T,P,Q=(torch.from_numpy(D[k][i].astype(np.int64)) for k in('types','ptrs','params'))
    with torch.inference_mode():
        ctx,bank,_=m.encode(o); bk=m.ptr_k(bank); prev=torch.zeros_like(ctx); used=torch.zeros(B,S.NT,dtype=torch.bool); alive=torch.ones(B,dtype=torch.bool); r={k:np.zeros((B,3),np.float32) for k in('nt','np','nf','et','ep_','ef','nleg')}; ar=torch.arange(B)
        def pe(l): lp=torch.log_softmax(l.double(),-1); return lp,-(lp.exp()*lp).sum(-1)
        for k in range(3):
            q=m.q_in(ctx+prev); tm=o['type_mask']&~used; tm[:,0]|=~tm.any(-1); l,e=pe(m.type_head(q).float().masked_fill(~tm,NEG)); t=torch.where(alive,T[:,k],0)
            r['nt'][:,k]=(-l[ar,t]*alive).numpy(); r['et'][:,k]=(e*alive).numpy()
            te=m.type_emb(t); hp=alive&~m.no_ptr[t]; pm=o['ptr_mask'][ar,t]; sc=(m.ptr_q(q+te).unsqueeze(1)*bk).sum(-1).float()/m.d**.5; sc=torch.where(pm.any(-1,keepdim=True),sc.masked_fill(~pm,NEG),0*sc)
            l,e=pe(sc); p=torch.where(hp,P[:,k],0); r['np'][:,k]=(-l[ar,p]*hp).numpy(); r['ep_'][:,k]=(e*hp).numpy(); r['nleg'][:,k]=(pm.sum(-1)*hp).numpy()
            pl=m.param_head(torch.cat([q+te,bank[ar,p]],-1)).float(); 
            from ofsi.rl2.model import PARAMMASK
            if PARAMMASK: pl=pl.masked_fill(~m.param_valid[t],NEG)
            l,e=pe(pl); hf=alive&m.uses_param[t]; r['nf'][:,k]=(-l[ar,Q[:,k]]*hf).numpy(); r['ef'][:,k]=(e*hf).numpy()
            used=used|F.one_hot(t,S.NT).bool(); used[:,0]=False; prev=prev+te*alive.unsqueeze(-1); alive=alive&(t!=0)
        if j==0: chk=m.act(o,actions={'types':T,'ptrs':P,'params':Q}); print('ecart max vs act',float((-chk['logp']-torch.from_numpy((r['nt']+r['np']+r['nf']).sum(1))).abs().max()),flush=True)
    for k in r:R[k].append(r[k])
    if j==1280: print(seed,N,'s/1000:',(time.time()-t0)/1.4,flush=True)
out={k:np.concatenate(v) for k,v in R.items() if v}; out.update({k:D[k] for k in('types','ptrs','params','ep','step','win')}); out['att']=D['atts'][:,8:,1].astype(np.float32).sum(1); out['self']=D['self'].astype(np.float32); out['tm']=np.unpackbits(D['type_mask'].reshape(N,-1),axis=1)[:,:S.NT]
np.savez(f'{O}contra_it7/sc_{seed}.npz',**out); print(seed,'ok',time.time()-t0,flush=True)
