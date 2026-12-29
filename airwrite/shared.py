"""Mac HTTP adapters for the exact Python modules deployed to RK3568."""
from collections import OrderedDict
import hashlib
import json
import math
from pathlib import Path
import re
import tempfile
from threading import Lock
from uuid import uuid4

from board.app.calculator import Calculator
from board.app.motion import Detector

SETTINGS = Path(__file__).resolve().parents[1] / 'board/app/settings.json'
LIMITS = dict(startLevel=(2, 5), stopLevel=(.7, 2.6), pause=(.22, .8),
              guard=(.1, .5), returnPause=(.1, .45), skipAfter=(.35, 1.6))


def validate(config):
    if not isinstance(config, dict) or config.keys() != LIMITS.keys():
        raise ValueError('需要完整的六项分笔参数')
    for name, (low, high) in LIMITS.items():
        value = config[name]
        if type(value) not in (int, float) or not low <= value <= high:
            raise ValueError(f'{name} 超出范围')
    if config['startLevel'] <= config['stopLevel'] or config['skipAfter'] < config['guard']:
        raise ValueError('请检查起停阈值和复位时间')
    return config


def settings():
    return validate(json.loads(SETTINGS.read_text()))


def save(config):
    validate(config)
    with tempfile.NamedTemporaryFile('w', dir=SETTINGS.parent, delete=False) as f:
        json.dump(config, f, indent=2, allow_nan=False)
        f.write('\n')
    path = Path(f.name)
    try:
        path.chmod(0o644)
        path.replace(SETTINGS)
    finally:
        path.unlink(missing_ok=True)
    return config


def calculate(req):
    calc = Calculator()
    text, action = req['text'], req['action']
    if not re.fullmatch(r'[0-9+−×/]{0,64}', text):
        raise ValueError('算式无效')
    calc.text = text
    if req.get('done'):
        calc.edit('equals')
    if action in ('back', 'clear', 'equals'):
        calc.edit(action)
    elif re.fullmatch(r'[0-9+−×/~]', action):
        calc.begin()
        calc.choose(action, 0)
    else:
        raise ValueError('未知操作')
    return dict(text=calc.text, result=calc.result)


def check_rows(rows, limit):
    if not isinstance(rows, list) or not 1 <= len(rows) <= limit:
        raise ValueError('采样长度错误')
    for row in rows:
        if (not isinstance(row, list) or len(row) != 5
                or row[1] not in ('accel', 'gyro')
                or any(type(x) not in (float, int) or not math.isfinite(x)
                       or abs(x) > 1e12 for x in (row[0], *row[2:]))):
            raise ValueError('六轴记录格式错误')


# One detector per active tab. Rotate the token so requests cannot repeat a batch.
streams = OrderedDict()
stream_lock = Lock()


def motion(req):
    rows = req['rows']
    check_rows(rows, 12000)
    if req.get('token'):
        with stream_lock:
            d = streams.pop(req['token'], None)
        if d is None:
            raise ValueError('分笔会话已过期，请重新开始')
    else:
        start = float(req['start'])
        if not math.isfinite(start) or not 0 <= rows[0][0]-start <= .12:
            raise ValueError('采样中断，请重新开始')
        d = Detector(validate(req['config']), start)
    history, events = [], []
    for row in rows:
        last = d.last
        event = d.feed(row)
        if d.last != last:
            history.append((d.last, d.power, d.state, d.onset))
        if isinstance(event, str):
            events.append(dict(error=event, detectedAt=d.last))
        elif event:
            a, b = event
            events.append(dict(start=a, seconds=b-a, detectedAt=d.last))
    token = uuid4().hex
    with stream_lock:
        streams[token] = d
        if len(streams) > 32:
            streams.popitem(last=False)
    return dict(token=token, state=d.state, quiet=d.quiet, moved=d.moved,
                returnStart=getattr(d, 'return_start', None), last=d.last,
                events=events, history=history)


def check_models():
    root = SETTINGS.parents[2]
    for line in SETTINGS.with_name('model.sha256').read_text().splitlines():
        expected, name = line.split(maxsplit=1)
        if hashlib.sha256((root/name).read_bytes()).hexdigest() != expected:
            raise ValueError(f'模型文件不匹配，请核对 V2 转换版本 {name}')
