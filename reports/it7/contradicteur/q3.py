import sys;sys.path.insert(0,'/tmp/claude-0/s/731809206086/scratchpad/contra_it7')
from lib import *
a,b=load('ref'),load('new'); W=120800006
k=b['ep']==W; e=[x for x in json.load(open(P+'it7/meta_1208.json'))['episodes'] if x['ep']==W]; print(e)
for q in range(0,1050,100):
    m=k&(b['step']>=q)&(b['step']<q+100); T=b['types'][m]; print(q,round(b['nll'][m].mean(),2),'ent',round(b['ent'][m].mean(),2),{c:round(b[c][m].sum(1).mean(),2) for c in('nt','np','nf')},{S.TYPES[t]:int((T==t).any(1).sum()) for t in np.unique(T) if t})
m=np.flatnonzero(k); o=m[np.argsort(-b['nll'][m])[:12]]
for i in o: print(int(b['step'][i]),round(b['nll'][i],1),[S.TYPES[t] for t in b['types'][i]],b['nt'][i].round(1),b['np'][i].round(1),b['nf'][i].round(1))
def table(b,nm):
    print('=====',nm); 
    c=lambda D,v,k=None:mean(agg(D,D['ok'] if k is None else k,v))
    tot=c(b,b['nll'])-c(a,a['nll']); print('ref',c(a,a['nll']),'new',c(b,b['nll']),'hausse',tot,'rap',rap(agg(a,a['ok'],a['nll']),agg(b,b['ok'],b['nll'])))
    print('entropie ref/new',c(a,a['ent']),c(b,b['ent']),rap(agg(a,a['ok'],a['ent']),agg(b,b['ok'],b['ent'])),'exces nll-ent',c(a,a['nll']-a['ent']),c(b,b['nll']-b['ent']))
    q=boot(agg(b,b['ok'],b['nll']-b['ent']),seed=2)-boot(agg(a,a['ok'],a['nll']-a['ent']),seed=1); print(' diff exces IC',np.percentile(q,[2.5,97.5]).round(3))
    for x,y,n in(('nt','et','type'),('np','ep_','cible'),('nf','ef','fraction')):
        u,v,w,z=c(a,a[x].sum(1)),c(b,b[x].sum(1)),c(a,a[y].sum(1)),c(b,b[y].sum(1)); print(f'  {n:9s} nll {u:.3f}->{v:.3f} ({(v-u)/tot:+.0%} hausse) ent {w:.3f}->{z:.3f}  exces {u-w:+.3f}->{v-z:+.3f}')
    r=[]
    for t in range(S.NT):
        f=lambda D,q:c(D,(q*(D['types']==t)).sum(1)) if t else c(D,(q*(D['types']==0)).sum(1))
        fr=lambda D:c(D,((D['types']==t)&(D['types']>0)).any(1))
        n1,n2=[f(D,D['nt']+D['np']+D['nf']) for D in(a,b)]; e1,e2=[f(D,D['et']+D['ep_']+D['ef']) for D in(a,b)]
        r.append((n2-n1,S.TYPES[t],n1,n2,fr(a),fr(b)))
    for x in sorted(r,reverse=True): 
        if abs(x[0])>.004: print(f'   {x[1]:20s} nll/dec {x[2]:.3f}->{x[3]:.3f} {x[0]/tot:+.0%}  freq/1000 {1000*x[4]:.0f}->{1000*x[5]:.0f}  nll par ordre {x[2]/max(x[4],1e-9):.2f}->{x[3]/max(x[5],1e-9):.2f}')
    for n,g in(('20',lambda D:D['bots']==20),('100',lambda D:D['bots']==100),('dead',lambda D:D['dead']),('non dead',lambda D:~D['dead']),('win',lambda D:D['end']=='win'),('loss',lambda D:D['end']=='loss_winner_other'),('<=300 avant mort',lambda D:D['dead']&(D['left']<=300)),('<=100 avant mort',lambda D:D['dead']&(D['left']<=100)),('dead, >300',lambda D:D['dead']&(D['left']>300)),('step<100',lambda D:D['step']<100),('100-300',lambda D:(D['step']>=100)&(D['step']<300)),('300-600',lambda D:(D['step']>=300)&(D['step']<600)),('600-900',lambda D:(D['step']>=600)&(D['step']<900)),('900+',lambda D:D['step']>=900),('att=0',lambda D:D['att']<=0),('att>.3',lambda D:D['att']>.3)):
        md='pool'; A,B=[agg(D,g(D)&D['ok'],D['nll']) for D in(a,b)];A2,B2=[agg(D,g(D)&D['ok'],D['ent']) for D in(a,b)]
        try: R=rap(A,B) if n not in('20','100') else [round(mean(B,md)/mean(A,md),3)]
        except Exception as z: R=str(z)
        print(f'   {n:18s} ep {len(A[0])}/{len(B[0])} part {A[3].sum()/a["ok"].sum():.2f}/{B[3].sum()/b["ok"].sum():.2f} nll {mean(A,md):.3f}->{mean(B,md):.3f} ent {mean(A2,md):.3f}->{mean(B2,md):.3f} rap strat {R}')
table(b,'complet'); k=b['ep']!=W; table({q:v[k] for q,v in b.items()},'sans '+str(W))
