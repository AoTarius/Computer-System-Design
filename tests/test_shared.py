import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from airwrite import shared
from airwrite.dataset import LABELS
from airwrite.features import candidates
from board.app.motion import Detector


class SharedTests(unittest.TestCase):
    def test_calculator_candidates(self):
        logits = np.full(len(LABELS), -10.)
        logits[LABELS.index('plus')] = 2
        logits[LABELS.index('4')] = 1.5
        logits[LABELS.index('1')] = .2
        for text in ('', '12+', '12−', '12×', '12/'):
            top = candidates(logits, LABELS, expression=text)
            self.assertEqual(top[0][0], '4')
            self.assertGreater(top[0][1], .4)
            self.assertTrue(all(name.isdigit() for name, _ in top))
        self.assertEqual(candidates(logits, LABELS, expression='12')[0][0], 'plus')
        self.assertEqual(candidates(logits, LABELS, True, True), [])
        logits[LABELS.index('confirm')] = 3
        self.assertEqual(candidates(logits, LABELS, expression='12')[0][0], 'confirm')
        self.assertLess(candidates(np.zeros(15), LABELS, expression='')[0][1], .4)

    def test_settings(self):
        config = shared.settings()
        with tempfile.TemporaryDirectory() as folder, patch.object(shared, 'SETTINGS', Path(folder)/'test.json'):
            shared.save(config)
            for changes in [dict(pause=.1), dict(startLevel=2, stopLevel=2.2),
                            dict(skipAfter=.35, guard=.4), dict(pause=float('nan'))]:
                with self.assertRaises(ValueError):
                    shared.save(dict(config, **changes))
                self.assertEqual(shared.settings(), config)
            shared.save(dict(config, pause=.5))
            self.assertEqual(shared.settings()['pause'], .5)

    def test_arithmetic(self):
        for expr, value in [('12+3×4','24'),('12×35','420'),('4−6','−2'),('9/2','4.5'),
                            ('8/2×4','16'),('1/3×3','1'),('1/3','≈ 0.3333333333')]:
            state = dict(text='')
            for symbol in expr+'~':
                state = shared.calculate(dict(text=state['text'], action=symbol))
            self.assertEqual(state['result'], value)
            self.assertEqual(shared.calculate(dict(text=expr, done=True, action='back')),
                             dict(text=expr, result=''))
        for text in ['7/0','1 + 2','7/']:
            with self.assertRaises(ValueError):
                shared.calculate(dict(text=text, action='equals'))

    def test_reposition(self):
        d = Detector(dict(shared.settings(), pause=.28, guard=.2, returnPause=.18, skipAfter=.9),0)
        events = []
        tick = 0

        def hold(n, power):
            nonlocal tick
            for _ in range(n):
                tick += 1
                event = d.step(tick/30, power)
                if event:
                    events.append(event)

        hold(20,4)
        self.assertEqual(d.state, 'settle')
        hold(15,0)
        hold(32,6)
        hold(7,0)
        self.assertFalse(events)
        hold(12,6)
        hold(11,0)
        self.assertEqual(d.state,'returning')
        hold(32,9)
        hold(4,0)
        hold(8,7)
        end = tick/30
        hold(7,0)
        self.assertEqual(d.state,'waiting')
        hold(30,6)
        hold(11,0)
        self.assertEqual(len(events),2)
        self.assertGreater(events[1][0],end)
        hold(18,0)
        self.assertEqual(d.state,'returning')
        hold(11,0)
        self.assertEqual(d.state,'waiting')
        hold(6,4)
        hold(20,0)
        self.assertIn('太短',events[-1])
        hold(200,4)
        self.assertIn('过久',events[-1])

    def test_incremental(self):
        rows = [[i/30,s,(-1)**i * 3000 * (30<i<65),0,0]
                for i in range(120) for s in ('accel','gyro')]
        req = dict(start=0,config=shared.settings())
        baseline = shared.motion(dict(req,rows=rows))
        self.assertEqual(len(baseline['events']),1)
        events = []
        for i in range(0,len(rows),7):
            state = shared.motion(dict(req,rows=rows[i:i+7]))
            events.extend(state['events'])
            req = dict(token=state['token'])
        self.assertEqual(events,baseline['events'])
        self.assertEqual(state['state'],baseline['state'])
