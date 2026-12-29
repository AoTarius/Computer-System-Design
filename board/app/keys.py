"""RK3568 adc-keys only. Release the exclusive input grab when the UI exits."""
import fcntl
import os
from contextlib import contextmanager

ESC, DOWN, UP, MENU = 1, 114, 115, 139
KEYS = {ESC: 'ESC', DOWN: 'V−', UP: 'V+', MENU: 'MENU'}
EVIOCGRAB = 0x40044590  # _IOW('E', 0x90, int) on Linux aarch64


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
        self.focus = 'auto'
        self.block_until = 0

    def choices(self, session):
        if session.digits:
            items = ['switch', 'exit', 'back', 'clear', 'pause']
        else:
            picks = [f'pick/{session.revision}/{i}' for i in range(min(3, len(session.top)))]
            items = ['switch', 'exit', *picks, 'single', 'timed', 'auto', 'back', 'clear', 'equals']
        if self.focus not in items:
            self.focus = 'pause' if session.digits else 'auto'
        return items

    def event(self, session, code, value, now):
        if code not in KEYS or value not in (0, 1):
            return
        if value == 1:
            if self.held is None:
                self.held = code
            return
        if self.held != code:
            return
        self.held = None
        self.block_until = now + .18
        items = self.choices(session)
        if code == DOWN:
            self.focus = items[(items.index(self.focus) + 1) % len(items)]
        elif code == ESC:
            self.focus = 'pause' if session.digits else 'auto'
        else:
            action = self.focus if code == UP else ('pause' if session.digits else 'equals')
            print('Key', KEYS[code], action, flush=True)
            if action.startswith('pick/'):
                self.focus = 'auto'
            elif action == 'switch':
                self.focus = 'auto' if session.digits else 'pause'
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
                action = self.event(session, code, value, now)
                if action == 'exit':
                    return True
                if action:
                    session.control(action)

    def snapshot(self, session):
        items = self.choices(session)
        return dict(button=self.focus, position=items.index(self.focus)+1, total=len(items))
