"""Summarize the grouped V3 orientation trials; run after evaluate_v3."""
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

from airwrite.training.evaluate_v3 import LABELS, MODES, OUT, SEEDS, VIEWS

NAMES = list(MODES)


def read(name, table):
    with (OUT/name/(table+'.csv')).open() as f:
        return list(csv.DictReader(f))


def pct(rows, test):
    return round(100*sum(test(r) for r in rows)/len(rows), 2)


def accuracy(rows):
    return pct(rows, lambda r:r['truth']==r['top'])


def metrics(rows):
    fours=[r for r in rows if r['truth']=='4']
    plus=[r for r in rows if r['truth']=='plus']
    return dict(n=len(rows), top=accuracy(rows),
                accepted=pct(rows,lambda r:r['truth']==r['top'] and float(r['score'])>=.4),
                four=accuracy(fours), plus=accuracy(plus),
                four_pass=pct(fours,lambda r:r['top']=='4' and float(r['score'])>=.4),
                four_plus=pct(fours,lambda r:r['top']=='plus'),
                plus_four=pct(plus,lambda r:r['top']=='4'),
                masked=pct(fours,lambda r:r['digit']=='4' and float(r['digit_score'])>=.4))


def summarize():
    result={}
    split=None
    for name in NAMES:
        cv=read(name,'cv')
        b=read(name,'batch_b')
        assert len(cv)==len(SEEDS)*150*len(VIEWS) and len(b)==20*len(VIEWS)
        keys={(r['seed'],r['file'],r['axis'],r['angle']):r['fold'] for r in cv}
        assert len(keys)==len(cv)
        if split is not None:
            assert keys==split
        split=keys
        groups=defaultdict(list)
        for r in cv:
            angle=int(r['angle'])
            groups[str(abs(angle))].append(r)
            if angle:
                groups[r['axis']+str(angle)].append(r)
                groups['rotated'].append(r)
        result[name]={}
        for key,rows in groups.items():
            score=metrics(rows)
            seeds=[accuracy([r for r in rows if int(r['seed'])==seed]) for seed in SEEDS]
            counts=Counter((r['truth'],r['top']) for r in rows)
            score.update(lo=min(seeds),hi=max(seeds),
                         matrix=[[counts[a,c] for c in LABELS] for a in LABELS])
            result[name][key]=score
        for angle in [0,15,30,45]:
            subset=[r for r in b if abs(int(r['angle']))==angle]
            result[name][str(angle)]['batch_b']=accuracy(subset)
    with (OUT/'summary.csv').open('w',newline='') as f:
        fields=['model','view','n','top','lo','hi','accepted','four','four_pass','four_plus','plus','plus_four','masked','batch_b']
        w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore')
        w.writeheader()
        for name,groups in result.items():
            for key,values in groups.items():
                w.writerow(dict(model=name,view=key,**values))
    return result


def trials():
    if not all((OUT/f).exists() for f in ('stability.csv','replay.csv')):
        return []
    with (OUT/'stability.csv').open() as f:
        runs = list(csv.DictReader(f))
    with (OUT/'replay.csv').open() as f:
        clips = list(csv.DictReader(f))

    def correct(rows):
        return sum(r['choices']=='12+35~' and r['result']=='47' for r in rows)

    result = []
    for name in NAMES:
        group = [r for r in runs if r['model']==name]
        sample = [r for r in clips if r['model']==name]
        if len(group)!=5 or len(sample)!=19:
            return []
        digits = [str(sum(int(r[d+'_correct']) for r in group))+'/50' for d in '23']
        axes = [str(correct(r for r in sample if r['axis']==a))+'/6' for a in 'XYZ']
        result.append([name, *digits, str(correct(group))+'/5', *axes])
    return result


def main():
    data=summarize()
    template = Path(__file__).with_name('v3_report.html')
    html = template.read_text().replace('__RESULTS__', json.dumps(data))
    (OUT/'report.html').write_text(html.replace('__TRIALS__',json.dumps(trials())))
    for name,groups in data.items():
        print(name, [(k,v['top'],v['four'],v['four_plus'],v['masked']) for k,v in groups.items() if len(k)<=2 or k=='rotated'])


if __name__=='__main__':
    main()
