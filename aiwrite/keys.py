"""RK3568 adc-keys only. Release the exclusive input grab when the UI exits."""
import fcntl
import os
from contextlib import contextmanager
from calculator import SYMBOLS

ESC, DOWN, UP, MENU = 1, 114, 115, 139
KEYS = {ESC: 'ESC', DOWN: 'V−', UP: 'V+', MENU: 'MENU'}
EVIOCGRAB = 0x40044590  # _IOW('E', 0x90, int) on Linux aarch64
LONG_US = 700000


@contextmanager
def board_keys():
    from imu import find_event
    path = find_event('adc-keys')
    with open(path, 'rb', buffering=0) as device:
        os.set_blocking(device.fileno(), False)
        fcntl.ioctl(device, EVIOCGRAB, 1)
        print('Keys ready', path, flush=True)
        yield device


class Keypad:
    def __init__(self):
        self.held = None
        self.options = []
        self.focus = 0
        self.feedback = ''
        self.until = 0
        self.block_until = 0

    def menu(self, session):
        self.focus = 0
        choices = []
        if not session.digits:
            for i, (label, score) in enumerate(session.top):
                symbol = SYMBOLS.get(label, label)
                choices.append((f'候选 {symbol}   {score:.0%}', f'pick/{session.revision}/{i}'))
            choices.extend([('计算  =', 'equals'), ('输入一笔', 'single'), ('连续输入', 'timed')])
        choices.extend([('自动输入', 'auto'), ('退格', 'back'), ('清空', 'clear'),
                        ('切换计算器' if session.digits else '数字识别', 'switch'),
                        ('返回', 'cancel'), ('退出程序', 'exit')])
        self.options = choices

    def event(self, session, us, code, value, now):
        if code not in KEYS or value not in (0, 1):
            return
        if value == 1:
            if self.held is None:
                self.held = (code, us)
            return
        if not self.held or code != self.held[0]:
            return
        long_press = us-self.held[1] >= LONG_US
        self.held = None
        self.block_until = now+.18
        key = KEYS[code]
        if self.options:
            if code == DOWN:
                self.focus = (self.focus + (-1 if long_press else 1)) % len(self.options)
                return
            title, action = ('返回', 'cancel') if code == ESC else self.options[self.focus]
            self.options = []
        elif code == ESC or (code == UP and long_press) or (code == MENU and session.digits):
            self.menu(session)
            return
        elif code == UP:
            title, action = ('继续', 'pause') if session.mode == 'paused' else ('暂停', 'pause')
        elif code == DOWN:
            title, action = ('清空', 'clear') if long_press else ('退格', 'back')
        else:
            title, action = '计算', 'equals'
        self.feedback = key+'  ·  '+title
        self.until = now+.8
        print('Key', key, action, flush=True)
        if action == 'cancel':
            return
        return action

    def read(self, session, device, now):
        from imu import EVENT
        batch = device.read(EVENT.size*32)
        if batch == b'':
            raise RuntimeError('adc-keys disconnected')
        if batch:
            for sec, us, kind, code, value in EVENT.iter_unpack(batch):
                if kind == 0 and code == 3:
                    self.held = None
                if kind != 1:
                    continue
                action = self.event(session, sec*1000000+us, code, value, now)
                if action == 'exit':
                    return True
                if action:
                    session.control(action)

    def snapshot(self, now):
        return dict(menu=[name for name, _ in self.options], focus=self.focus,
                    key=KEYS[self.held[0]] if self.held else self.feedback if now<self.until else '')
