"""Verify matching A splits and replay held-out B through the actual Mac runtime."""
import csv
import json
from pathlib import Path
import numpy as np
from airwrite.dataset import LABELS
from airwrite.recognize import Recognizer

out=Path("artifacts/cnn_v2")
base=Path("artifacts/cnn_cv15")
report=['# AirCalc 模型验证','',
        'A 组 15 类各 10 条，分层五折，每折从头训练 20 轮。重复实验使用种子 42–46。B 组只含数字 2，参与选型，未参与训练。','',
        '| 模型 | A 首轮五折 | A 五轮平均 | A 五轮宏平均 F1 | B 数字 2 |',
        '|---|---:|---:|---:|---:|']
names={'baseline':'原模型','amp':'幅度增强','time':'时间增强','combined':'综合增强',
       'norm':'单样本归一化','weightedaug':'V2 六轴增强','accelaug':'V2 加速度增强'}
b=sorted(Path('data/real/caq_b/2').glob('*.csv'))
assert len(b)==10
replays=[]
detail=[]
for key,name in names.items():
    path=base if key=='baseline' else out/key
    runs=json.loads((path/'results.json').read_text())
    with (path/'predictions.csv').open() as f:
        records=list(csv.DictReader(f))
    splits={(r['seed'],r['file']):r['fold'] for r in records}
    if key=='baseline':
        reference=splits
    assert len(splits)==len(records)==150*len(runs)
    assert all(reference[k]==v for k,v in splits.items())
    model=Recognizer(path/'full',LABELS)
    hits=0
    for file in b:
        with file.open() as f:
            rows=[[float(t),s,int(x),int(y),int(z)] for t,s,x,y,z in list(csv.reader(f))[1:]]
        top=model.predict(rows,0,2.5)['top']
        hits+=int(top[0][0]=='2')
        replays.append([key,file.name,*[v for pair in top for v in pair]])
    avg=np.mean([r['accuracy'] for r in runs])
    f1=np.mean([r['macro_f1'] for r in runs])
    metrics=f'{avg:.2%} | {f1:.4f}' if len(runs)==5 else '— | —'
    report.append(f"| {name} | {runs[0]['accuracy']:.2%} | {metrics} | {hits}/{len(b)} |")
    if len(runs)==5:
        cm=np.sum([r['confusion'] for r in runs],axis=0)
        errors=', '.join(f'{LABELS[i]} → {LABELS[j]} ({cm[i,j]})' for i,j in zip(*np.nonzero(cm)) if i!=j)
        detail.append(f'- {name}　{errors}')
report+=['','## A 组误判方向与次数','',*detail,'',
         '默认采用加速度增强版，六轴均参与静止检测，分类仅使用三轴加速度。六轴增强版对两组传感器分别按每条样本去均值和归一化，陀螺仪通道乘 0.25。两版均在训练阶段加入时间形变、幅度扰动、小角度旋转和噪声。','',
         'B 组的 10 条记录来自同一次采集，不能代表所有类别或新用户表现。请使用新的独立采集批次评价泛化能力。']
(out/'report.md').write_text('\n'.join(report))
with (out/'replay.csv').open('w',newline='') as f:
    w=csv.writer(f)
    w.writerow(['variant','file','first','score1','second','score2','third','score3'])
    w.writerows(replays)
print('\n'.join(report))
