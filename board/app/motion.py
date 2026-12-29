"""Shared streaming detector for Mac and RK3568. All timestamps are sensor seconds."""
from collections import deque
from math import sqrt


def strength(samples, scale):
    n = len(samples)
    peak = 0.
    for k in (2, 3, 4):
        mean = sum(r[k] for r in samples) / n
        peak = max(peak, sqrt(sum((r[k]-mean)**2 for r in samples)/n)/scale)
    return peak


class Detector:
    def __init__(self, config, after):
        self.cfg = config
        self.last = self.earliest = after
        self.state = 'settle'
        self.onset = self.quiet = self.burst = None
        self.moved = False
        self.power = 0.
        self.streams = {'accel': deque(), 'gyro': deque()}
        self.pending = []
        self.latest = {}
        self.rows = deque()

    def feed(self, row):
        t, name = row[:2]
        if name in self.latest and not 0 < t-self.latest[name] <= .12:
            raise ValueError('采样中断')
        self.latest[name] = t
        self.pending.append(row)
        if len(self.pending) > 15 or t-min(self.latest.values()) > .15:
            raise ValueError('六轴不同步')
        if len(self.latest) < 2:
            return
        end = min(self.latest.values())
        self.pending.sort(key=lambda r:r[0])
        while self.pending and self.pending[0][0] <= end:
            sample = self.pending.pop(0)
            t, sensor = sample[:2]
            self.rows.append(sample)
            while self.rows[0][0] < t-8:
                self.rows.popleft()
            stream = self.streams[sensor]
            stream.append(sample)
            while stream[0][0] < t-.15:
                stream.popleft()
            a, g = self.streams['accel'], self.streams['gyro']
            if t-self.last < .025 or min(len(a),len(g)) < 4:
                continue
            self.last = t
            self.power = max(strength(a,250), strength(g,25))
            result = self.step(t,self.power)
            if result is not None:
                return result

    def step(self, t, power):
        c = self.cfg
        high = c['startLevel']
        if self.state == 'settle':
            if power >= high:
                self.quiet = None
            elif self.quiet is None:
                self.quiet = t
            elif t-self.quiet >= .22:
                self.state = 'waiting'
            return
        if self.state == 'returning':
            elapsed = t-self.return_start
            self.moved |= power >= high
            if self.moved:
                if power >= high*.85:
                    self.quiet = None
                elif self.quiet is None:
                    self.quiet = t
                if elapsed < c['guard'] or self.quiet is None or t-self.quiet < c['returnPause']:
                    return
                self.earliest = self.quiet
            else:
                if elapsed < c['skipAfter']:
                    return
                self.earliest = self.return_start
            self.state = 'waiting'
            self.quiet = None
            return
        if self.state == 'waiting':
            if power >= high and self.onset is None:
                self.onset = t
            if power < high*.8:
                self.onset = None
            if self.onset is not None and t-self.onset >= .09:
                self.state = 'writing'
                self.levels = []
                self.quiet = self.burst = None
            return

        self.levels.append(power)
        typical = sorted(self.levels)[int(.8*len(self.levels))]
        limit = min(high-.01, 2.65, max(c['stopLevel'], typical*.29))
        if power < limit:
            if self.quiet is None:
                self.quiet = t
            self.burst = None
        elif self.quiet is not None:
            if self.burst is None:
                self.burst = t
            if t-self.burst >= .09 or power > limit*2.2:
                self.quiet = None
        duration = (t if self.quiet is None else self.quiet)-self.onset
        if self.quiet is not None and self.burst is None and t-self.quiet >= c['pause']:
            start = max(self.earliest,self.onset-.35)
            self.onset = None
            if duration < .30:
                self.state = 'waiting'
                return '动作太短，请重写'
            end = self.quiet+.20
            self.state = 'returning'
            self.return_start = t
            self.moved = False
            self.quiet = None
            return start, end
        if duration > 6:
            self.state = 'settle'
            self.quiet = self.onset = None
            return '持续运动过久，请重写'
