"""Replay saved hand gestures through ONNX and the webpage's arithmetic engine."""
from pathlib import Path
import csv
import json
import subprocess
import sys
from airwrite.dataset import LABELS
from airwrite.recognize import Recognizer

if __name__ == "__main__":
    net = Recognizer(Path(sys.argv[1] if len(sys.argv)>1 else "artifacts/cnn_v2/accelaug/full"), LABELS)
    decoded = {}
    for name in LABELS:
        path = sorted((Path("data/real/caq_a") / name).glob("*.csv"))[4]
        with path.open() as f:
            rows = [[float(t), tag, int(x), int(y), int(z)]
                    for t, tag, x, y, z in list(csv.reader(f))[1:]]
        decoded[name] = net.predict(rows, 0, 2.5)["top"][0][0]
    print(decoded,flush=True)
    subprocess.run(["node", "-e", """
const {AirCalc}=require('./web/calculator.js')
const decoded=JSON.parse(process.argv[1])
const glyphs=[...'0123456789+−×/~']
const labels=[...Object.keys(decoded)]
for(const [input,expected] of [['12×35~','420'],['8+6/2~','11'],['5−9~','−4']]){
 const c=new AirCalc()
 for(const token of input)c.input(glyphs[labels.indexOf(decoded[labels[glyphs.indexOf(token)]])])
 console.log(c.text,'=',c.result.value)
 require('node:assert/strict').equal(c.result.value, expected)
}
""", json.dumps(decoded)],check=True)
