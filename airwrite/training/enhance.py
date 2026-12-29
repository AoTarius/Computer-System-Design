"""AirCalc V2. Never fit or standardize using validation records."""
import csv
import json
from pathlib import Path
import time
import numpy as np
import torch
from torch import nn
import onnx
import onnxruntime as ort
from airwrite.training.train import dataset
from airwrite.training.model import airwrite
from airwrite.dataset import LABELS
from airwrite.features import LENGTH, load_sample

ROOT = Path('artifacts/cnn_v2')
MODES = ('amp', 'time', 'combined', 'norm', 'enhanced')
EPOCHS = 20


def level_acceleration(a):
    """Align estimated gravity to +Z by the shortest rotation, leaving yaw free."""
    g = a[:, :, :, :10].mean(3, keepdim=True)
    g = g / g.square().sum(1, keepdim=True).clamp_min(1e-8).sqrt()
    x, y, z = g.split(1, dim=1)
    ax, ay, az = a.split(1, dim=1)
    # Rodrigues rotation about g cross +Z. The experiment uses face-up poses.
    h = (x*ax + y*ay) / (1 + z).clamp_min(1e-5)
    aligned = torch.cat((ax-x*(az+h), ay-y*(az+h), x*ax+y*ay+z*az), dim=1)
    return torch.where(z < -.9999, torch.cat((ax,-ay,-az), dim=1), aligned)


class CenterScale(nn.Module):
    """Keep relative XYZ amplitudes within each sensor. Export with ONNX."""
    def __init__(self, mode):
        super().__init__()
        self.mode=mode

    def forward(self, x):
        if "channel" in self.mode:
            v=x-x.mean(3,keepdim=True)
            return v / ((v*v).mean(3,keepdim=True)+1e-5).sqrt()
        if "accel" in self.mode:x=x[:,:3]
        if "gyro" in self.mode:x=x[:,3:]
        if self.mode == "levelaccel":
            x = level_acceleration(x)
        if "accel" in self.mode or "gyro" in self.mode:
            v=x-x.mean(3,keepdim=True)
            return v / ((v*v).mean((1,3),keepdim=True)+1e-5).sqrt()
        parts = []
        for u in (x[:, :3], x[:, 3:]):
            v = u - u.mean(3, keepdim=True)
            parts.append(v / ((v*v).mean((1, 3), keepdim=True) + 1e-6).sqrt())
        if self.mode=="weightedaug": parts[1] = parts[1]*.25
        return torch.cat(parts, 1)


def augment(z, mode):
    n = len(z)
    if mode in ('time', 'combined', 'enhanced','local','localtime'):
        # Same monotonic time change on all six channels, border replication.
        t = torch.linspace(-1,1,LENGTH)[None,:]
        rate = torch.empty(n,1).uniform_(.78,1.28)
        offset = torch.empty(n,1).uniform_(-.16,.16)
        warp = torch.empty(n,1).uniform_(-.16,.16)
        grid = (t*rate + offset + warp*(1-t*t)).clamp(-1,1)
        grid = torch.stack((grid, torch.zeros_like(grid)), -1)[:,None]
        z = nn.functional.grid_sample(z,grid,padding_mode='border',align_corners=True)
    if mode in ('amp','combined','enhanced'):
        gain = torch.empty(n,1,1,1).uniform_(-.65,.65).exp()
        v = z.mean(3,keepdim=True)
        z = (z-v)*gain + v
    if mode in ('combined','enhanced','local'):
        # Small shared rotation of both XYZ triples, around sensor means.
        angles = torch.randn(n,3)*.075
        x,y,w = angles.unbind(1)
        zero = torch.zeros_like(x)
        skew = torch.stack((zero,-w,y,w,zero,-x,-y,x,zero),1).view(n,3,3)
        rot = torch.eye(3)+skew+.5*(skew@skew)
        a = z.view(n,2,3,LENGTH)
        c = a.mean(3,keepdim=True)
        z = ((rot[:,None]@(a-c))+c).reshape_as(z)
        z = z + torch.randn_like(z)*.025
    return z


def fit(x,y,tr,seed,mode,epochs=EPOCHS, *, transform=None):
    torch.manual_seed(seed)
    # Shared scalar per sensor preserves the geometry of XYZ.
    if mode not in ('amp','time','combined'):
        mean = torch.zeros(1,6,1,1)
        std = torch.tensor([2000.,2000.,2000.,200.,200.,200.]).view_as(mean)
        cnn = airwrite(15)
        if mode.startswith("local"):
            cnn[5] = nn.AvgPool2d((1,5))
            cnn[-1] = nn.Linear(128*5,15)
        if "accel" in mode or "gyro" in mode:
            cnn[0][0]=nn.Conv2d(3,32,(1,5),padding=(0,2),bias=False)
        net = nn.Sequential(CenterScale(mode), cnn)
    else:
        mean = x[tr].mean((0,2,3),keepdim=True)
        std = x[tr].std((0,2,3),keepdim=True).clamp_min(1e-5)
        net = airwrite(15)
    z = (x-mean)/std
    opt = torch.optim.Adam(net.parameters(),lr=.002)
    for epoch in range(epochs):
        net.train()
        for ids in torch.randperm(len(tr)).split(16):
            b = tr[ids.numpy()]
            opt.zero_grad(set_to_none=True)
            batch = transform(z[b]) if transform else augment(z[b],"enhanced" if mode.endswith("aug") else mode)
            loss = nn.functional.cross_entropy(net(batch),y[b])
            loss.backward()
            opt.step()
    net.eval()
    with torch.no_grad():
        logits=net(z)
    return net,mean,std,logits


def inputs():
    paths=[p for c in LABELS for p in sorted((Path('data/real/caq_a')/c).glob('*.csv'))]
    x,y=dataset(paths,LABELS)
    assert torch.all(y.bincount()==10)
    bfiles=sorted(Path('data/real/caq_b/2').glob('*.csv'))
    b=torch.from_numpy(np.stack([load_sample(p) for p in bfiles]))
    return paths,x,y,b


def trial(mode):
    _,x,y,b=inputs()
    t=time.monotonic()
    net,m,s,l=fit(x,y,np.arange(len(x)),42,mode)
    with torch.no_grad():
        p=net((b-m)/s).softmax(1)
    print(mode,round(time.monotonic()-t,2),int((l.argmax(1)==y).sum()),p.argmax(1).tolist(),p[:,2].numpy().round(2),flush=True)


if __name__=='__main__':
    torch.set_num_threads(1)
    for mode in MODES:
        trial(mode)
