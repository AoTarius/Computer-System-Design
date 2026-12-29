"""Rotate both raw streams before applying the Mac calculator pipeline."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
import torch

from airwrite import shared
from airwrite.dataset import LABELS
from airwrite.recognize import Recognizer
from airwrite.training.evaluate_v3 import MODES, OUT, VIEWS, rotation
from board.app.calculator import Calculator, SYMBOLS


def replay(model, rows, events):
    calc = Calculator()
    choices = []
    for event in events:
        if 'error' in event:
            continue
        pred = model.predict(rows, event['start'], event['seconds'], segmented=True,
                             expression='' if calc.result else calc.text)
        if not pred['top']:
            choices.append('?')
            continue
        label, score = pred['top'][0]
        choices.append(SYMBOLS.get(label, label))
        if score < .4:
            return ''.join(choices), calc.result, 'low confidence'
        calc.begin()
        try:
            calc.choose(label, 0)
        except ValueError as error:
            return ''.join(choices), calc.result, str(error)
        if calc.result:
            return ''.join(choices), calc.result, 'computed'
    return ''.join(choices), calc.result, 'unfinished'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('recording', type=Path)
    args = parser.parse_args()
    record = json.loads(args.recording.read_text())
    folders = {n: OUT/n/'full' for n in MODES}
    folders['V2'] = Path('artifacts/cnn_v2/accelaug/full')
    models = {n: Recognizer(p, LABELS) for n,p in folders.items()}
    config = shared.settings()
    xyz = np.asarray([r[2:] for r in record['rows']])
    with (OUT/'replay.csv').open('w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['axis','angle','windows','model','choices','result','status'])
        for axis, deg in VIEWS:
            unit = torch.eye(3)[['XYZ'.index(axis) if deg else 0]]
            matrix = rotation(unit, torch.tensor([float(deg)]))[0].numpy()
            rows = [[t,s,*v] for (t,s,*_),v in zip(record['rows'], (xyz@matrix.T).tolist())]
            events = shared.motion(dict(start=record['start'], rows=rows, config=config))['events']
            count = sum('start' in e for e in events)
            for name, model in models.items():
                writer.writerow([axis,deg,count,name,*replay(model, rows, events)])


if __name__ == '__main__':
    main()
