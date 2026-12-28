"""Compare two batches with the frozen calculator model, no training."""
from pathlib import Path
import csv
import numpy as np
from airwrite.dataset import LABELS
from airwrite.recognize import Recognizer
from airwrite.features import load_sample

net = Recognizer(Path('artifacts/cnn_cv15/full'), LABELS)
out = Path('artifacts/digit2_check')
out.mkdir(parents=True,exist_ok=True)


def read(batch, label='2'):
    files = sorted(Path('data/real/caq_'+batch,label).glob('*.csv'))
    return files, np.stack([load_sample(p)[:,0] for p in files])


def centered(x):
    return x - x.mean(2,keepdims=True)


def replay(x):
    z = (x[:,:,None].astype(np.float32)-net.mean)/net.std
    logits = np.stack([net.runtime.run(None,{'imu':v[None]})[0][0] for v in z])
    w = np.exp(logits-logits.max(1,keepdims=True))
    return w/w.sum(1,keepdims=True)


def energy(x):
    return np.linalg.norm(centered(x).reshape(-1,2,3,100),axis=2)


def waveform(a,b,k):
    series = [energy(x)[:,k] for x in (a,b)]
    peak = max(s.max() for s in series)
    svg = '<svg viewBox="0 0 500 240">'
    for t in range(6):
        x=44+t*86
        svg+=f'<path stroke="#dae2ea" d="M{x} 12v192"/><text x="{x-7}" y="224">{t*.5:g}s</text>'
    for j in range(4):
        y=204-64*j
        svg+=f'<path stroke="#dae2ea" d="M44 {y}h430"/><text x="0" y="{y+4}">{peak*j/3:.0f}</text>'
    for s,color in zip(series,['#087d81','#cc5022']):
        for i,v in enumerate([*s,s.mean(0)]):
            pts=' '.join(f'{44+430*t/99:.1f},{204-192*y/peak:.1f}' for t,y in enumerate(v))
            svg+=f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="{3 if i==len(s) else 1}" opacity="{1 if i==len(s) else .18}"/>'
    return svg+'</svg>'


_,a=read('a')
files,b=read('b')
p=replay(b)
half=replay(b-centered(b)*.5)
corrected=b.copy()
corrected[:,:3]+=a[:,:3,:6].mean((0,2))[None,:,None]-b[:,:3,:6].mean(2,keepdims=True)
full=np.concatenate([read('a',d)[1] for d in LABELS])
truth=np.repeat(np.arange(15),10)
print('B correct, original / offset / half',*[sum(replay(x).argmax(1)==2) for x in (b,corrected,b-centered(b)*.5)])
print('A correct, original / half',*[sum(replay(x).argmax(1)==truth) for x in (full,full-centered(full)*.5)])
for x in (a,b):
    e=energy(x)**2
    print('RMS',np.sqrt(e.mean(2)).mean(0),'gyro center',((e[:,1]@np.linspace(0,2.5,100))/e[:,1].sum(1)).mean())

html='''<!doctype html><meta charset="utf-8"><title>AirCalc · 数字 2 回放</title>
<style>body{max-width:1050px;margin:32px auto;padding:0 3%;font:16px/1.55 system-ui;color:#1a3448}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:20px}svg{width:100%;font:12px monospace}table{width:100%;border-collapse:collapse;text-align:center;font-variant-numeric:tabular-nums}td,th{border-bottom:1px solid #d7e2eb;padding:6px}th{background:#edf3f6}b{color:#087d81}strong{color:#cc5022}</style>
<h1>数字 2 · 同一模型，两批书写</h1>
<p><b>A 训练批次</b> 与 <strong>B 验证批次</strong> 各 10 条。细线为单次记录，粗线为组内平均。先减去每轴均值，再计算三轴合成幅度。纵轴为驱动读数，时间轴统一到 2.5 秒。</p><main>'''
for k,title in enumerate(['加速度波动','角速度波动']):
    html+=f'<section><h3>{title}</h3>'+waveform(a,b,k)+'</section>'
html+='</main><h2>B 批逐条回放</h2><table><tr><th>序号</th><th>原始文件</th><th>预测</th><th>2 的得分</th><th>3 的得分</th><th>5 的得分</th><th>波动减半后预测</th></tr>'
for i,f in enumerate(files):
    html+=f'<tr><td>{i+1}</td><td>{f.name}</td><td>{LABELS[p[i].argmax()]}</td>'+''.join(f'<td>{p[i,j]:.1%}</td>' for j in [2,3,5])+f'<td>{LABELS[half[i].argmax()]}</td></tr>'
html+='</table><p>最后一列仅用于敏感性测试。各轴保留本条均值，围绕均值的波动缩小一半。模型权重、波形时序及原始文件均未更改。模型得分为 softmax 输出。</p>'
(out/'index.html').write_text(html)
