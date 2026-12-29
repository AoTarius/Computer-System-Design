"""UI actions and timed or automatic handwriting on the board sensor clock."""
from collections import deque

from calculator import Calculator, SYMBOLS
from motion import Detector


class Session:
    def __init__(self, config, model):
        self.config, self.model = config, model
        self.calc = Calculator()
        self.digits = False
        self.history = ''
        self.mode = 'auto'
        self.detector = None
        self.trace = deque(maxlen=65)
        self.top, self.ms = [], 0
        self.notice = ''
        self.anchor = None
        self.revision = 0

    def reset(self, mode):
        self.mode = mode
        self.detector = self.anchor = None
        self.trace.clear()
        self.notice = ''

    def control(self, cmd):
        if cmd.startswith('pick'):
            _, revision, index = cmd.split('/')
            i = int(index)
            if int(revision) != self.revision or i >= len(self.top) or self.digits:
                return
            self.reset('paused')
            try:
                self.calc.choose(self.top[i][0], i)
                self.notice = '已改选，点自动输入继续'
            except ValueError as exc:
                self.notice = str(exc)
            return
        if cmd == 'switch':
            self.digits = not self.digits
            self.reset('auto')
        elif cmd in ('auto', 'single', 'timed', 'pause'):
            self.reset('paused' if self.mode == cmd else
                       ('auto' if self.mode == 'paused' else 'paused') if cmd == 'pause' else cmd)
        elif cmd in ('back', 'clear', 'equals'):
            self.reset('auto' if self.mode == 'auto' and cmd != 'equals' else 'paused')
            if self.digits:
                self.history = '' if cmd == 'clear' else self.history[:-1]
            else:
                try:
                    self.calc.edit(cmd)
                except ValueError as exc:
                    self.notice = str(exc)
        self.top, self.ms = [], 0
        self.calc.chosen = -1
        self.revision += 1

    def recognize(self, window):
        expression = None if self.digits else ('' if self.calc.result else self.calc.text)
        self.top, self.ms = self.model.predict(self.detector, window, self.digits,
                                               expression=expression)
        self.revision += 1
        self.notice = ''
        print('prediction', self.top, self.ms, 'ms', flush=True)
        if self.mode == 'single':
            self.mode = 'paused'
        if not self.top:
            self.notice = '动作不明显，请重写'
            return
        label, score = self.top[0]
        if self.digits:
            if score >= .4:
                self.history = (self.history+label)[-12:]
            else:
                self.notice = '请重写这一笔'
            return
        self.calc.begin()
        if score < .4:
            self.mode = 'paused'
            self.notice = '得分较低，请点候选或重新输入'
            return
        try:
            self.calc.choose(label, 0)
        except ValueError as exc:
            self.notice = str(exc)
            self.mode = 'paused'
        if self.calc.result:
            self.mode = 'paused'

    def feed(self, row):
        t = row[0]
        if self.detector is None:
            self.detector = Detector(self.config, t)
            self.anchor = t+2
        if self.mode == 'paused':
            return
        d = self.detector
        last = d.last
        try:
            event = d.feed(row)
        except ValueError as exc:
            self.reset(self.mode)
            self.notice = str(exc)
            return
        if self.mode == 'auto':
            if isinstance(event, str):
                self.notice = event
            elif event:
                self.recognize(event)
            elif d.state == 'writing':
                self.notice = ''
        elif len(d.latest) == 2 and min(d.latest.values()) >= self.anchor+2.5:
            self.recognize((self.anchor, self.anchor+2.5))
            self.anchor = t+2
        if last != d.last:
            self.trace.append([round(d.power, 2), self.phase(t)])

    def phase(self, t):
        if self.mode == 'paused':
            return 'paused'
        if self.mode == 'auto':
            return self.detector.state if self.detector else 'settle'
        return 'ready' if t < self.anchor else 'writing'

    def snapshot(self, t):
        d = self.detector
        phase = self.phase(t)
        remaining = 0
        if self.mode in ('single','timed'):
            remaining = max(0, self.anchor + (2.5 if phase == 'writing' else 0) - t)
        return dict(phase=phase, mode=self.mode, digits=self.digits, history=self.history,
                    expr=self.calc.text, result=self.calc.result, chosen=self.calc.chosen,
                    top=[[SYMBOLS.get(k,k),v] for k,v in self.top], ms=self.ms, revision=self.revision,
                    trace=list(self.trace), note=self.notice, remaining=round(remaining,1),
                    moved=bool(d and d.moved), closing=bool(d and self.mode=='auto' and
                    phase=='writing' and d.quiet is not None))
