"""Mac-only orientation experiment. Never write production artifacts."""
import argparse
from functools import partial
import csv
import json
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
import torch

from airwrite.dataset import LABELS
from airwrite.features import LENGTH, load_sample
from airwrite.training.enhance import EPOCHS, augment, fit, inputs

OUT = Path('artifacts/cnn_v3')
SEEDS = range(42, 47)
MODES = {'V2': 'accelaug', 'V3-A': 'accelaug', 'V3-B': 'enhanced',
         'V3-C': 'accelaug', 'V3-D': 'weightedaug', 'V3-E': 'levelaccel'}
ANGLE = {'V3-A': 45, 'V3-B': 45, 'V3-C': 30, 'V3-D': 45, 'V3-E': 30}
VIEWS = [('base', 0)] + [(axis, deg) for axis in 'XYZ' for deg in (-45,-30,-15,15,30,45)]


def rotation(axes, degrees):
    """Rodrigues matrices for a batch of unit axes and signed angles."""
    x, y, z = axes.unbind(1)
    zero = torch.zeros_like(x)
    k = torch.stack((zero,-z,y,z,zero,-x,-y,x,zero),1).reshape(-1,3,3)
    t = torch.deg2rad(degrees).view(-1,1,1)
    return torch.eye(3) + t.sin()*k + (1-t.cos())*(k@k)


def rotate(x, r):
    # One rigid change of coordinates per clip, shared across time and sensors.
    return (r[:,None] @ x.reshape(-1,2,3,LENGTH)).reshape_as(x)


def wide(x, limit=45):
    z = augment(x, 'time')
    n = len(z)
    gain = torch.empty(n,1,1,1).uniform_(-.65,.65).exp()
    center = z.mean(3, keepdim=True)
    z = (z-center)*gain + center
    axes = torch.nn.functional.normalize(torch.randn(n,3), dim=1)
    axes[::2] = torch.eye(3)[torch.randint(3, ((n+1)//2,))]
    r = rotation(axes, torch.empty(n).uniform_(-limit,limit))
    return rotate(z, r) + torch.randn_like(z)*.025


def views(x):
    return torch.stack([x]+[rotate(x,rotation(torch.eye(3)[['XYZ'.index(axis)]],
                                                torch.tensor([float(deg)])))
                            for axis,deg in VIEWS[1:]])


def train(x,y,tr,seed,name):
    transform = None if name == 'V2' else partial(wide, limit=ANGLE[name])
    return fit(x,y,tr,seed,MODES[name],transform=transform)


def evaluate(paths,x,y,name):
    folder = OUT/name
    folder.mkdir(parents=True,exist_ok=True)
    with (folder/'cv.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['seed','fold','file','axis','angle','truth','top','score','digit','digit_score'])
        for seed in SEEDS:
            rng=np.random.default_rng(seed)
            folds=np.full(len(paths),-1)
            for i in range(len(LABELS)):
                folds[rng.permutation(np.flatnonzero(y.numpy()==i))]=np.repeat(np.arange(5),2)
            hits=0
            for k in range(5):
                tr,va=np.flatnonzero(folds!=k),np.flatnonzero(folds==k)
                assert len(tr)==120 and np.all(np.bincount(y[va].numpy())==2)
                net,m,s,_=train(x,y,tr,seed+k,name)
                with torch.no_grad():
                    z=(views(x[va]).flatten(0,1)-m)/s
                    logits=net(z).reshape(len(VIEWS),len(va),-1)
                    scores,pred=logits.softmax(-1).max(-1)
                    ds,dp=logits[:,:,:10].softmax(-1).max(-1)
                hits+=int((pred[0]==y[va]).sum())
                for j,(axis,deg) in enumerate(VIEWS):
                    for i,idx in enumerate(va):
                        w.writerow([seed,k+1,paths[idx],axis,deg,LABELS[y[idx]],LABELS[pred[j,i]],
                                    float(scores[j,i]),int(dp[j,i]),float(ds[j,i])])
            f.flush()
            print(name,seed,'base',hits,flush=True)


def export(x,y,b,name):
    folder=OUT/name/'full'
    folder.mkdir(parents=True,exist_ok=True)
    net,m,s,_=train(x,y,np.arange(len(x)),42,name)
    torch.save(net.state_dict(),folder/'airwrite.pt')
    meta=dict(labels=LABELS,length=LENGTH,mean=m.flatten().tolist(),std=s.flatten().tolist(),
              source='real',training='caq_a',seed=42,epochs=EPOCHS,variant=name)
    (folder/'meta.json').write_text(json.dumps(meta,indent=2))
    path=str(folder/'airwrite.onnx')
    z=(torch.cat((x,b))-m)/s
    with torch.no_grad():
        ref=net(z).numpy()
    torch.onnx.export(net,z[:1],path,opset_version=12,input_names=['imu'],output_names=['logits'])
    onnx.checker.check_model(path)
    rt=ort.InferenceSession(path,providers=['CPUExecutionProvider'])
    actual=np.concatenate([rt.run(None,{'imu':v[None].numpy()})[0] for v in z])
    np.testing.assert_allclose(actual,ref,rtol=1e-4,atol=1e-5)
    print(name,'ONNX max error',abs(actual-ref).max(),flush=True)
    return rt


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--models', nargs='+', choices=list(MODES), default=list(MODES))
    args = parser.parse_args()
    torch.set_num_threads(1)
    paths,x,y,_=inputs()
    bfiles=sorted(Path('data/real/caq_b').glob('[23]/*.csv'))
    b=torch.from_numpy(np.stack([load_sample(p) for p in bfiles]))
    assert len(b)==20
    for name in args.models:
        evaluate(paths,x,y,name)
        if name=='V2':
            rt=ort.InferenceSession('artifacts/cnn_v2/accelaug/full/airwrite.onnx',
                                     providers=['CPUExecutionProvider'])
        else:
            rt=export(x,y,b,name)
        with (OUT/name/'batch_b.csv').open('w',newline='') as f:
            w=csv.writer(f)
            w.writerow(['file','axis','angle','truth','top'])
            for (axis,deg),batch in zip(VIEWS,views(b)):
                for p,clip in zip(bfiles,batch):
                    z=clip/torch.tensor([2000.]*3+[200.]*3).view(6,1,1)
                    pred=rt.run(None,{'imu':z[None].numpy()})[0].argmax()
                    w.writerow([p,axis,deg,p.parent.name,LABELS[pred]])


if __name__=='__main__':
    main()
