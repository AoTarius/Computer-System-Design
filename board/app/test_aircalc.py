import json
from pathlib import Path
import unittest
from unittest.mock import Mock

from calculator import Calculator, compute
from session import Session


class TestCalculator(unittest.TestCase):
    def test_arithmetic(self):
        for text, value in [('12+35','47'),('12+3×4','24'),('12×35','420'),
                            ('8/2×4','16'),('4−6','−2'),('9/2','4.5'),
                            ('1/3×3','1'),('1/3','≈ 0.3333333333')]:
            self.assertEqual(compute(text), value)
        for text in ['7/0', '1++2', '8/', '1 + 3']:
            with self.assertRaises(ValueError):
                compute(text)

    def test_correction(self):
        calc = Calculator()
        for key in ['7','divide','1']:
            calc.begin()
            calc.choose(key,0)
        calc.choose('2',1)
        calc.edit('equals')
        self.assertEqual(calc.result,'3.5')
        calc.edit('back')
        self.assertEqual((calc.text,calc.result),('7/2',''))
        calc.edit('back')
        self.assertEqual(calc.text,'7/')

    def test_expression_context(self):
        model = Mock()
        model.predict.return_value = ([], 1)
        session = Session({}, model)
        for text, result, digits, expected in [
            ('', '', False, ''), ('12+', '', False, '12+'), ('12', '', False, '12'),
            ('12+35', '47', False, ''), ('12+', '', True, None)
        ]:
            session.calc.text, session.calc.result, session.digits = text, result, digits
            session.recognize((0, 2))
            self.assertEqual(model.predict.call_args.kwargs['expression'], expected)

    def test_modes(self):
        config = json.loads(Path(__file__).with_name('settings.json').read_text())
        model = Mock()
        model.predict.return_value = ([['1',.7],['2',.2],['3',.1]],1.5)
        session = Session(config,model)
        session.control('single')
        for i in range(145):
            for sensor in ['accel','gyro']:
                session.feed([i/30,sensor,0,0,0])
        self.assertEqual(session.mode,'paused')
        self.assertEqual(model.predict.call_count,1)
        self.assertEqual(model.predict.call_args[0][1],(2,4.5))
        session.control('pick/2/1')
        self.assertEqual(session.calc.text,'2')
        session.control('timed')
        for i in range(285):
            for sensor in ['accel','gyro']:
                session.feed([i/30,sensor,0,0,0])
        self.assertEqual(session.calc.text,'211')
        session.control('pick/2/1')
        self.assertEqual(session.calc.text,'211')
        session.control('switch')
        self.assertTrue(session.digits)
        session.control('switch')
        self.assertEqual(session.calc.text,'211')
        model.predict.return_value = ([['plus',.35],['2',.32],['3',.3]],1.5)
        session.recognize((0,2))
        self.assertEqual(session.mode,'paused')
        self.assertEqual(session.calc.text,'211')


if __name__ == '__main__':
    unittest.main()
