import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from sandbox_store import Store, initial, publish, start, answer


class DemoTests(unittest.TestCase):
    def test_daily(self):
        data = initial()
        run = start(data, '2026-12-25')
        rows = [row[:] for row in data['words']]
        rows[0][-1] = '早飯'
        publish(data, rows)
        self.assertIs(start(data, '2026-12-25'), run)
        self.assertEqual(run['version'], 1)
        second = start(data, '2026-12-26')
        for entry in ['', '', '', 'breakfast', 'bus', 'pencil', '錯', '早飯', '公車', '鉛筆']:
            answer(second, entry)
        self.assertTrue(second['events'][3]['首次'])
        self.assertFalse(second['events'][4]['首次'])
        self.assertFalse(second['events'][4]['原目標'])
        self.assertEqual(second['events'][4]['原始作答'], '早飯')
        with self.assertRaises(ValueError):
            answer(second, '鉛筆')

    def test_editor(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, VOCAB_SANDBOX_TEST_DB=str(Path(tmp)/'db')):
            app = AppTest.from_file('sandbox_app.py')
            app.secrets['demo'] = dict(teacher='teacher', teacher_password='sample',
                                       student='student', student_password='sample2')
            app.run()
            app.text_input[0].set_value('teacher')
            app.text_input[1].set_value('invalid')
            app.button[0].click().run()
            self.assertTrue(app.error)
            app.text_input[0].set_value('teacher')
            app.text_input[1].set_value('sample')
            app.button[0].click().run()
            app.text_input(key='1-0-4').set_value('早飯')
            app.button[-1].click().run()
            self.assertFalse(app.exception)
            self.assertEqual(Store(os.environ['VOCAB_SANDBOX_TEST_DB']).read()[1]['words'][0][-1], '早飯')
