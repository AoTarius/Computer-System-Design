"""Check full-data fit variability on the separate 2/3 batch and one recording."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
import torch

from airwrite import shared
from airwrite.features import load_sample
from airwrite.training.evaluate_v3 import MODES, OUT, SEEDS, inputs, train
from airwrite.training.replay_v3 import replay
from airwrite.recognize import Recognizer
from airwrite.dataset import LABELS


class TorchRuntime:
    def __init__(self, net):
        self.net = net

    def run(self, outputs, feed):
        with torch.no_grad():
            return [self.net(torch.from_numpy(feed['imu'])).numpy()]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('recording',type=Path)
    record = json.loads(parser.parse_args().recording.read_text())
    events = shared.motion(dict(record,config=shared.settings()))['events']
    torch.set_num_threads(1)
    _,x,y,_ = inputs()
    files = sorted(Path('data/real/caq_b').glob('[23]/*.csv'))
    b = torch.from_numpy(np.stack([load_sample(p) for p in files]))
    model = Recognizer(Path('artifacts/cnn_v2/accelaug/full'),LABELS)
    with (OUT/'stability.csv').open('w',newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['model','seed','2_correct','3_correct','choices','result','status'])
        for name in MODES:
            for seed in SEEDS:
                net,m,s,_ = train(x,y,np.arange(len(x)),seed,name)
                with torch.no_grad():
                    pred = net((b-m)/s).argmax(1).tolist()
                counts = [sum(int(p.parent.name)==label==q for p,q in zip(files,pred))
                          for label in [2,3]]
                model.mean,model.std = m[0].numpy(),s[0].numpy()
                model.runtime = TorchRuntime(net)
                row = [name,seed,*counts,*replay(model,record['rows'],events)]
                print(row,flush=True)
                writer.writerow(row)


if __name__=='__main__':
    main()
