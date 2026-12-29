import unittest
from keys import Keypad, UP, DOWN, MENU, ESC
from session import Session


class TestKeys(unittest.TestCase):
    def setUp(self):
        self.pad = Keypad()
        self.session = Session({}, None)

    def press(self, code):
        for value in (1, 2, 2, 0):
            action = self.pad.event(self.session, code, value, 0)
            if action and action != 'exit':
                self.session.control(action)
        return action

    def cycle(self, expected):
        for i, button in enumerate(expected):
            state = self.pad.snapshot(self.session)
            self.assertEqual(state['button'], button)
            self.assertEqual(state['total'], len(expected))
            self.assertIsNone(self.press(DOWN))
        self.assertEqual(self.pad.focus, expected[0])

    def test_calculator(self):
        self.cycle(['auto','back','clear','equals','switch','exit','single','timed'])
        self.press(UP)
        self.assertEqual(self.session.mode, 'paused')
        self.press(UP)
        self.assertEqual(self.session.mode, 'auto')
        self.session.calc.text = '12+35'
        for _ in range(3):
            self.press(DOWN)
        self.press(UP)
        self.assertEqual(self.session.calc.result, '47')

    def test_digits(self):
        for _ in range(4):
            self.press(DOWN)
        self.press(UP)
        self.assertTrue(self.session.digits)
        self.cycle(['pause','switch','exit','back','clear'])
        self.press(UP)
        self.assertEqual(self.session.mode,'paused')
        self.press(DOWN)
        self.press(UP)
        self.assertEqual(self.pad.focus,'auto')

    def test_candidates(self):
        self.session.top = [['1',.5],['2',.3],['3',.2]]
        self.session.calc.begin()
        self.session.calc.choose('1',0)
        self.cycle(['auto','back','clear','equals','switch','exit',
                    'pick/0/0','pick/0/1','pick/0/2','single','timed'])
        for _ in range(7):
            self.press(DOWN)
        self.press(UP)
        self.assertEqual(self.session.calc.text,'2')
        self.assertEqual(self.pad.snapshot(self.session)['button'],'auto')

    def test_shortcuts(self):
        self.press(DOWN)
        self.press(ESC)
        self.assertEqual(self.pad.focus,'auto')
        self.assertEqual(self.press(MENU),'equals')
