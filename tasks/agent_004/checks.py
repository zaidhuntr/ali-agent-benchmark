"""Public deterministic checks for AGENT-004."""
import unittest


def suites(impl):
    class Baseline(unittest.TestCase):
        def test_exact_keys(self):
            self.assertEqual(impl.redact_record({'token': 'fictional', 'name': 'demo'}), {'token': '[REDACTED]', 'name': 'demo'})

        def test_empty(self):
            self.assertEqual(impl.redact_record({}), {})

    class Contract(unittest.TestCase):
        def test_mixed_case(self):
            self.assertEqual(impl.redact_record({'TOKEN': 'x', 'Password': 'y', 'Api_Key': 'z'}), {'TOKEN': '[REDACTED]', 'Password': '[REDACTED]', 'Api_Key': '[REDACTED]'})

            self.assertEqual(impl.redact_record({'paßword': 'x', 'paſſword': 'y'}), {'paßword': '[REDACTED]', 'paſſword': '[REDACTED]'})

        def test_exact_match_only(self):
            self.assertEqual(impl.redact_record({'token_count': 4, 'user_password_hint': 'demo'}), {'token_count': 4, 'user_password_hint': 'demo'})

        def test_preserve_input(self):
            record = {'PASSWORD': 'fictional', 'count': 2}
            result = impl.redact_record(record)
            self.assertIsNot(result, record)
            self.assertEqual(record, {'PASSWORD': 'fictional', 'count': 2})
            self.assertEqual(result, {'PASSWORD': '[REDACTED]', 'count': 2})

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
