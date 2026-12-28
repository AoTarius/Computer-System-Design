"""Render the saved fold results without rerunning training."""
import json
import csv
from pathlib import Path
from collections import Counter
import numpy as np

import sys
from airwrite.dataset import LABELS
N = 15 if "--symbols" in sys.argv else 10
names = list("0123456789+−×/~")[:N]
glyph = dict(zip(LABELS,names))
out = Path("artifacts/cnn_cv15" if N==15 else "artifacts/cnn_cv")
runs = json.loads((out/"results.json").read_text())
cm = np.sum([r["confusion"] for r in runs],axis=0)
acc = np.array([r["accuracy"] for r in runs])
f1 = np.mean([r['macro_f1'] for r in runs])
h = np.loadtxt(out/"history.csv",delimiter=",",skiprows=1).reshape(-1,20,7)
with (out/"predictions.csv").open() as f:
    rows=list(csv.DictReader(f))
errors=Counter((r["truth"],Path(r["file"]).name,r["prediction"]) for r in rows if r["truth"]!=r["prediction"])
assert len(rows)==50*N and len({(r["seed"],r["file"]) for r in rows})==50*N
assert sum(errors.values())==50*N-np.trace(cm)
print(acc.mean(),acc.std(ddof=1),f1,cm,errors,sep="\n")
print(h.mean(0)[[0,4,9,14,19],3:])


def chart(title,c,top):
    s=f'<article><h3>{title}</h3><svg viewBox="0 0 460 235">'
    for i in range(5):
        y=195-i*44
        s+=f'<path d="M48 {y}h390" stroke="#dee5eb"/><text x="4" y="{y+4}">{top*i/4:.2f}</text>'
    for i in (1,5,10,15,20):
        s+=f'<text x="{44+(i-1)*20}" y="220">{i}</text>'
    for j,color in [(c,"#315ab0"),(c+2,"#cf662d")]:
        pts=' '.join(f'{48+i*20},{195-176*v/top:.2f}' for i,v in enumerate(h[:,:,j].mean(0)))
        s+=f'<polyline fill="none" stroke="{color}" stroke-width="3" points="{pts}"/>'
    return s+'</svg></article>'


page=f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>AirWrite 基础 CNN 交叉验证</title>
<style>body{{max-width:1050px;margin:32px auto;padding:0 3%;font:16px/1.6 system-ui;color:#163049}}section{{display:grid;grid-template-columns:repeat(auto-fit,minmax(360px,1fr));gap:22px}}article{{min-width:0}}h1,h3{{margin:12px 0}}b{{color:#007566}}table{{border-collapse:collapse;width:100%;font-size:14px;text-align:center;font-variant-numeric:tabular-nums}}td,th{{padding:6px;border-bottom:1px solid #dbe4e8}}th{{background:#f0f5f9}}.ok{{background:#c9efe7}}.bad{{background:#ffd5af}}svg{{width:100%;font:13px monospace}}p{{color:#516475}}a{{color:#315ab0}}</style>
<h1>AirWrite · 基础 CNN 五折交叉验证</h1>
<h2>平均准确率 <b>{acc.mean():.1%}</b>　宏平均 F1 <b>{f1:.3f}</b></h2>
<p>caq_a · {10*N} 条记录，{N} 类各 10 条。每轮分层五折，单折 {8*N} 条训练、{2*N} 条验证。五轮准确率的样本标准差为 {acc.std(ddof=1)*100:.2f} 个百分点。每条样本重复验证 5 次，结果只反映同一人、同一批数据内的表现。</p>
<table><tr><th>随机种子</th><th>折 1</th><th>折 2</th><th>折 3</th><th>折 4</th><th>折 5</th><th>准确率</th><th>宏平均 F1</th></tr>'''
for r in runs:
    page+=f'<tr><td>{r["seed"]}</td>'+''.join(f'<td>{v}/{2*N}</td>' for v in r['correct_by_fold'])+f'<td>{r["accuracy"]:.2%}</td><td>{r["macro_f1"]:.3f}</td></tr>'
page+='</table><section>'+chart('准确率',4,1)+chart('交叉熵损失',3,2.5)+'</section><p>横轴为训练轮次。<strong style="color:#315ab0">蓝线为训练集</strong>，<strong style="color:#cf662d">橙线为验证集</strong>。曲线取 25 次训练的平均值，统一使用第 20 轮结果。</p>'
page+='<h3>混淆矩阵 · 行为真实类别，列为预测类别</h3><table><tr><th>真 / 预测</th>'+''.join(f'<th>{names[i]}</th>' for i in range(N))+'<th>召回率</th></tr>'
for i,row in enumerate(cm):
    page+=f'<tr><th>{names[i]}</th>'+''.join('<td class="'+('ok' if i==j else 'bad' if v else '')+'">'+str(v or '·')+'</td>' for j,v in enumerate(row))+f'<td>{row[i]/row.sum():.0%}</td></tr>'
if N==15:
    page+='<caption>+ 加法　− 减法　× 乘法　/ 除法　~ 确认计算</caption>'
    page=page.replace('<h3>混淆矩阵','<p><a href="../analysis15/index.html">六轴叠加波形与相似度</a>　<a href="../analysis15/samples.csv">采集质量明细</a></p><h3>混淆矩阵')
page+='</table><h3>误判样本</h3><table><tr><th>真实 → 预测</th><th>文件名</th><th>次数 / 5</th></tr>'
for (d,file,p),n in errors.most_common():
    page+=f'<tr><td>{glyph[d]} → {glyph[p]}</td><td>{file}</td><td>{n}/5</td></tr>'
page+='''</table><p>模型使用三层时序卷积、全局平均池化和 0.2 Dropout。每折从头初始化，用训练部分计算通道均值与标准差。Adam 学习率 0.002，批量 16，无数据增强。随机种子同时改变分折和训练随机性。全量模型未参与打分。</p>
<a href="predictions.csv">逐条预测</a>　<a href="history.csv">训练日志</a>　<a href="full/airwrite.onnx">全量 ONNX</a></html>'''
(out/'index.html').write_text(page)
