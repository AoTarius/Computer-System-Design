"""Replay individual clips with synthetic stationary margins through the browser detector."""
import csv
import json
from collections import Counter
from pathlib import Path
import subprocess
from airwrite.dataset import LABELS
from airwrite.recognize import Recognizer


def padded(path):
    with path.open() as f:
        rows = [[float(t),s,int(x),int(y),int(z)] for t,s,x,y,z in list(csv.reader(f))[1:]]
    for sensor in ('accel','gyro'):
        stream = [r for r in rows if r[1] == sensor]
        for i in range(1, 30):
            rows.append([stream[0][0]-i/30,*stream[0][1:]])
            rows.append([stream[-1][0]+i/30,*stream[-1][1:]])
    return sorted(rows)


if __name__ == '__main__':
    paths = sorted(Path('data/real').glob('caq_[ab]/*/*.csv'))
    clips = [padded(p) for p in paths]
    script = """
    const {MotionDetector}=require('./web/motion.js')
    const clips=JSON.parse(require('fs').readFileSync(0,'utf8'))
    console.log(JSON.stringify(clips.map(rows=>new MotionDetector(-.97).feed(rows))))
    """
    results = json.loads(subprocess.check_output(['node','-e',script],text=True,input=json.dumps(clips)))
    model = Recognizer(Path('artifacts/cnn_v2/accelaug/full'), LABELS)
    stats = Counter()
    for path,rows,events in zip(paths,clips,results):
        label = path.parent.name
        windows = [e for e in events if 'start' in e]
        if len(windows)!=1:
            stats['split' if windows else 'miss']+=1
            print(path.parent, path.name, events)
            continue
        stats['single']+=1
        for mode,offset in [('detected',0),('tight',-.30),('medium',-.15)]:
            w=windows[0]
            top=model.predict(rows,w['start']-offset,w['seconds']+2*offset,segmented=True)['top']
            if top and top[0][0]==label:
                stats[mode]+=1
            elif mode=='detected':
                print(path.parent,path.name,round(w['seconds'],2),top[:1])
    print(stats)
