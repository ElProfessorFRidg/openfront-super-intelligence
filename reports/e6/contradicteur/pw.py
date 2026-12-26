import math
def lpmf(k,n,p): return math.lgamma(n+1)-math.lgamma(k+1)-math.lgamma(n-k+1)+(k*math.log(p) if k else 0)+((n-k)*math.log(1-p) if n-k else 0)
def cdf(k,n,p): return sum(math.exp(lpmf(i,n,p)) for i in range(k+1))
CR={}
def crit(D):
    if D in CR: return CR[D]
    k=-1; s=0
    for i in range(D//2+1):
        s+=math.comb(D,i)
        if 2*s/2**D<=0.05: k=i
        else: break
    CR[D]=k; return k
def power(n,d,g):
    q=(d+g)/(2*d); tot=0
    for D in range(max(0,int(n*d-6*math.sqrt(n*d))),int(n*d+6*math.sqrt(n*d))):
        pD=math.exp(lpmf(D,n,d)); k=crit(D)
        if k<0: continue
        tot+=pD*(cdf(k,D,1-q)+cdf(k,D,q))
    return tot
d=220/1080
for g in (0.01,0.02,0.025,0.03,0.035,0.04,0.05): print(g,round(power(1080,d,g),3))
