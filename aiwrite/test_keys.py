import unittest
from keys import Keypad, UP, DOWN, MENU, ESC
from session import Session


class TestKeys(unittest.TestCase):
    def setUp(self):
        self.pad = Keypad()
        self.session = Session({}, None)

    def press(self, code, long=False):
        for us, v in [(0,1),(50000,2),(900000 if long else 200000,0)]:
            action = self.pad.event(self.session, us, code, v, 0)
            if action:
                self.session.control(action)

    def test_controls(self):
        self.press(UP)
        self.assertEqual(self.session.mode, 'paused')
        self.press(UP)
        self.assertEqual(self.session.mode, 'auto')
        self.session.calc.text='12+35'
        self.press(MENU)
        self.assertEqual(self.session.calc.result,'47')
        self.press(DOWN)
        self.assertEqual(self.session.calc.text,'12+35')
        self.press(DOWN)
        self.assertEqual(self.session.calc.text,'12+3')
        self.press(DOWN,True)
        self.assertEqual(self.session.calc.text,'')

    def test_menu(self):
        self.session.top=[['1',.5],['2',.3],['3',.2]]
        self.session.calc.begin()
        self.session.calc.choose('1',0)
        self.press(UP,True)
        self.assertEqual(len(self.pad.options),12)
        self.press(DOWN)
        self.press(UP)
        self.assertEqual(self.session.calc.text,'2')
        self.press(ESC)
        self.press(DOWN,True)
        self.assertEqual(self.pad.focus,11)
        self.press(ESC)
        self.assertFalse(self.pad.options)
        self.assertEqual(self.session.calc.text,'2')


if __name__ == '__main__':
    unittest.main()
