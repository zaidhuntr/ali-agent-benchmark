"""Public deterministic checks for AGENT-005."""
import unittest


def suites(impl):
    class Baseline(unittest.TestCase):
        def test_success(self):
            self.assertEqual(impl.summarize(['success', 'success']), 'PASS')

        def test_failure(self):
            self.assertEqual(impl.summarize(['success', 'failed']), 'FAIL')

    class Contract(unittest.TestCase):
        def test_empty_and_unverified(self):
            for statuses in ([], ['not_tested'], ['success', 'not_tested']):
                with self.subTest(statuses=statuses):
                    self.assertEqual(impl.summarize(statuses), 'INCOMPLETE')

        def test_failure_precedence(self):
            self.assertEqual(impl.summarize(['not_tested', 'failed']), 'FAIL')
            self.assertEqual(impl.summarize(['failed', 'not_tested']), 'FAIL')

        def test_unknown(self):
            for statuses in (['unknown'], ['failed', 'unknown'], ['SUCCESS'], ['success '], [' success'], [None], [1], [[]], ['failed', {}]):
                with self.subTest(statuses=statuses):
                    with self.assertRaises(ValueError):
                        impl.summarize(statuses)

    loader = unittest.TestLoader()
    return loader.loadTestsFromTestCase(Baseline), loader.loadTestsFromTestCase(Contract)


if __name__ == '__main__':
    import sys
    import fixture
    if len(sys.argv) != 2 or sys.argv[1] not in ('baseline', 'contract'):
        raise SystemExit('Usage: python checks.py baseline|contract')
    suite = suites(fixture)[0 if sys.argv[1] == 'baseline' else 1]
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(0 if result.wasSuccessful() else 1)
