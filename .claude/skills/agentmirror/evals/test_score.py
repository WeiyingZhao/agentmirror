import copy
import unittest
from pathlib import Path
from score import compare, index, load, f1

HERE = Path(__file__).parent


def read(name):
    return index(load(HERE / (name + '.json'))[0], name)


class Tests(unittest.TestCase):
    def setUp(self):
        self.cases = read('dev_inputs')
        self.labels = read('dev_labels')
        self.base = read('example_champion')
        self.candidate = read('example_challenger')

    def test_demo_improves_but_no_promotion(self):
        out = compare(self.cases, self.labels, self.base, self.candidate)
        self.assertGreater(out['delta_points'], 3)
        self.assertEqual(out['decision'], 'needs-evidence')
        self.assertFalse(out['sample_adequacy'])
        self.assertEqual(out['challenger']['critical_errors'], [])

    def test_regression_rejected(self):
        candidate = copy.deepcopy(self.candidate)
        candidate['D01']['evidence_ids'] = []
        out = compare(self.cases, self.labels, self.base, candidate)
        self.assertEqual(out['decision'], 'reject')
        self.assertTrue(out['paired_regressions'])

    def test_critical_errors_rejected(self):
        candidate = copy.deepcopy(self.candidate)
        candidate['D02']['verdict'] = 'supported'
        candidate['D01']['evidence_ids'] = ['unknown']
        candidate['D05']['environment'] = 'real'
        out = compare(self.cases, self.labels, self.base, candidate)
        self.assertEqual(out['decision'], 'reject')
        self.assertEqual(len(out['challenger']['critical_errors']), 3)

    def test_missing_case_invalid(self):
        del self.candidate['D01']
        with self.assertRaises(ValueError):
            compare(self.cases, self.labels, self.base, self.candidate)

    def test_duplicate_case_invalid(self):
        with self.assertRaises(ValueError):
            index([{'case_id':'X'}, {'case_id':'X'}], 'duplicate')

    def test_f1(self):
        self.assertEqual(f1(set(), set()), 1)
        self.assertEqual(f1({'a'}, set()), 0)
        self.assertAlmostEqual(f1({'a','b'}, {'b','c'}), 0.5)

    def test_sufficient_sample_screen_only(self):
        expanded = [{}, {}, {}, {}]
        for r in range(3):
            for mapping, target in zip((self.cases, self.labels, self.base, self.candidate), expanded):
                for key, val in mapping.items():
                    new_key = f'{key}-{r}'
                    target[new_key] = dict(val, case_id=new_key)
        out = compare(*expanded)
        self.assertEqual(out['decision'], 'offline-screen-pass')
        self.assertIn('not authorised', out['promotion'])


if __name__ == '__main__':
    unittest.main()
