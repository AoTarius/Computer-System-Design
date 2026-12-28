"""Offline AirWrite batch audit. Run from caq, requires NumPy only."""
from pathlib import Path
import csv
import numpy as np
from airwrite.features import load_sample, LABELS
import sys
from airwrite.dataset import SYMBOLS
classes=LABELS+SYMBOLS if "--symbols" in sys.argv else LABELS
N=len(classes)

root=Path('data/real/caq_a')
files=[p for c in classes for p in sorted((root/c).glob('*.csv'))]
labels=np.array([classes.index(p.parent.name) for p in files])
groups=[np.flatnonzero(labels==i) for i in range(N)]
assert all(len(g)>=2 for g in groups)
X=np.stack([load_sample(p)[:,0,:] for p in files]).astype(float)
assert np.isfinite(X).all()
stats=[]
for p in files:
    with p.open() as f:
        rows=list(csv.reader(f))[1:]
    streams=[]
    for name in ['accel','gyro']:
        a=np.array([[float(t),float(x),float(y),float(z)] for t,n,x,y,z in rows if n==name])
        t=a[:,0]
        dt=np.diff(t)
        streams.append(t)
        stats.append([len(t),1/dt.mean(),1000*dt.max(),t[0],t[-1],np.ptp(a[:,1:],axis=0).min()])
    assert len(rows)==sum(map(len,streams))
stats=np.array(stats).reshape(-1,2,6)
print("distinct",len(set(a.tobytes() for a in X)))
print('min/max',stats.min(0),stats.max(0))
# Offset removal per axis, equal weight for acceleration and rotation.
Z=X-X.mean(2,keepdims=True)
def unit(a):
    return a/np.maximum(np.linalg.norm(a,axis=(1,2),keepdims=True),1e-10)
U=np.concatenate([unit(Z[:,:3]),unit(Z[:,3:])],axis=1)/np.sqrt(2)
def sim(u):
    raw=np.einsum('ict,jct->ij',u,u)
    best=raw.copy()
    lag=np.zeros_like(raw,int)
    for k in range(1,16):
        m=np.einsum('ict,jct->ij',u[:,:,k:],u[:,:,:-k])
        for score,offset in [(m,k),(m.T,-k)]:
            lag[score>best]=offset
            best=np.maximum(best,score)
    return raw,best,lag
raw,S,lag=sim(U)
def loo(m):
    a=m.copy()
    np.fill_diagonal(a,-np.inf)
    return labels[a.argmax(axis=1)]
def matrix(m):
    return np.array([[np.mean([m[i,j] for i in g for j in h if i!=j]) for h in groups] for g in groups])
M=matrix(S)
R=matrix(raw)
pred=loo(S)
conf=np.zeros((N,N),int)
np.add.at(conf,(labels,pred),1)
within=np.array([(S[i,groups[d]].sum()-S[i,i])/(len(groups[d])-1) for i,d in enumerate(labels)])
cross=np.array([max(S[i,g].mean() for j,g in enumerate(groups) if j!=d) for i,d in enumerate(labels)])
pair=np.triu_indices(len(X),1)
same=labels[pair[0]]==labels[pair[1]]
print('mean unaligned, aligned, cross',raw[pair][same].mean(),S[pair][same].mean(),S[pair][~same].mean())
print('quantiles',*[np.percentile(S[pair][m],[10,50,90]) for m in (same,~same)])
print('loo raw/aligned/acc/gyro',*[sum(loo(m)==labels) for m in [raw,S,sim(unit(Z[:,:3]))[1],sim(unit(Z[:,3:]))[1]]])
print('raw',np.round(R.diagonal(),2))
print(M.round(2));print(conf)
print('top pairs',sorted([(round(M[i,j],3),i,j) for i in range(N) for j in range(i)],reverse=True)[:8])
energy=np.linalg.norm(U,axis=1)**2
for g in groups:
    print(labels[g[0]],'within',within[g].round(2),'lag',np.median(abs(lag[np.ix_(g,g)][np.triu_indices(len(g),1)])), 'edge%',np.round(100*(energy[g,:5].sum(1)+energy[g,-5:].sum(1)),1))
for i in np.argsort(within-cross)[:14]:
    print(labels[i],i%10+1,files[i].name, round(within[i],3),round(cross[i],3),pred[i],np.round(np.ptp(X[i],1)).astype(int))

import json
from html import escape

out=Path("artifacts/analysis15" if N==15 else "artifacts/analysis")
out.mkdir(parents=True,exist_ok=True)
with (out/"samples.csv").open("w", newline="",encoding="utf-8-sig") as f:
    w=csv.writer(f)
    w.writerow(["类别","序号","文件","加速度帧","角速度帧","加速度Hz","角速度Hz","最长间隔ms","同类均值","最高异类均值","最近邻类别"])
    for d,g in enumerate(groups):
        for n,i in enumerate(g,1):
            w.writerow([classes[d],n,files[i].name,*stats[i,:,0].astype(int),*stats[i,:,1].round(3),round(stats[i,:,2].max(),3),round(within[i],4),round(cross[i],4),classes[pred[i]]])
# Shift each trace relative to its own class representative; no wraparound.
refs=[int(g[within[g].argmax()]) for g in groups]
payload=dict(names=list("0123456789+−×/~")[:N],x=U.round(5).tolist(),digits=labels.tolist(),files=[f.name for f in files],
             groups=[g.tolist() for g in groups],refs=refs,lag=lag[:,refs].tolist(),
             mat=M.round(4).tolist(),raw=R.round(4).tolist(),conf=conf.tolist(),
             within=within.round(3).tolist(),pred=pred.tolist())
template=Path(__file__).with_name("analysis_template.html").read_text()
(out/"index.html").write_text(template.replace("/*DATA*/",json.dumps(payload)))
