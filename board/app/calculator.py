"""AirCalc integer expressions with exact fractions until display."""
from fractions import Fraction
import re

SYMBOLS = {'plus': '+', 'minus': '−', 'multiply': '×', 'divide': '/', 'confirm': '~'}


def compute(text):
    if not re.fullmatch(r'[0-9]+(?:[+−×/][0-9]+)*', text):
        raise ValueError('请先补全算式')
    parts = re.split(r'([+−×/])', text)
    total, term = Fraction(0), Fraction(int(parts[0]))
    for op, value in zip(parts[1::2], parts[2::2]):
        n = int(value)
        if op == '×':
            term *= n
        elif op == '/':
            if not n:
                raise ValueError('除数不能为零，请退格修改')
            term /= n
        else:
            total += term
            term = Fraction(n if op == '+' else -n)
    total += term
    scale = 10**10
    q, remainder = divmod(abs(total.numerator)*scale, total.denominator)
    q += int(2*remainder >= total.denominator)
    sign = '−' if total < 0 and q else ''
    number = f'{q//scale}.{q%scale:010d}'.rstrip('0').rstrip('.')
    return ('≈ ' if remainder else '') + sign + number


class Calculator:
    def __init__(self):
        self.text = ''
        self.result = ''
        self.previous = None
        self.chosen = -1

    def edit(self, action):
        self.previous = None
        self.chosen = -1
        if action == 'equals':
            self.result = compute(self.text)
        else:
            if action == 'clear':
                self.text = ''
            elif not self.result:
                self.text = self.text[:-1]
            self.result = ''

    def begin(self):
        self.previous = self.text, self.result
        self.chosen = -1

    def choose(self, label, index):
        if self.previous is None:
            return
        text, result = self.previous
        symbol = SYMBOLS.get(label, label)
        if symbol == '~':
            result = compute(text)
        else:
            if result:
                if not symbol.isdigit():
                    raise ValueError('先写数字，或退格返回原算式')
                text, result = '', ''
            if not symbol.isdigit() and not text[-1:].isdigit():
                raise ValueError('这里需要数字，请改选或重写')
            if len(text) >= 64:
                raise ValueError('算式已满，请退格或清空')
            text += symbol
        self.text, self.result, self.chosen = text, result, index
