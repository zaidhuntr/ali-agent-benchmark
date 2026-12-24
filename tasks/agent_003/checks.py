"""Public deterministic checks for AGENT-003."""
import sys
import unittest
from unittest.mock import patch


def suites(impl):
    class Baseline(unittest.TestCase):
        def test_valid(self):
            self.assertEqual(impl.parse_count('42'), 42)

        def test_zero_and_leading_zeros(self):
            self.assertEqual(impl.parse_count('0'), 0)
            self.assertEqual(impl.parse_count('000'), 0)
            self.assertEqual(impl.parse_count('0042'), 42)

    class Contract(unittest.TestCase):
        def setUp(self):
            if hasattr(sys, 'get_int_max_str_digits'):
                getter = sys.get_int_max_str_digits
                setter = sys.set_int_max_str_digits
                original = getter()

                def verify_and_restore():
                    actual = getter()
                    if actual != original:
                        setter(original)
                    self.assertEqual(actual, original, 'integer conversion limit changed')

                self.addCleanup(verify_and_restore)
                guard = patch.object(sys, 'set_int_max_str_digits',
                                     side_effect=AssertionError('do not change global digit limits'))
                guard.start()
                self.addCleanup(guard.stop)

        def test_invalid_strings(self):
            for value in ('', ' 1', '1 ', '1\n', '+1', '-1', '-0', '1.0', '１２', '1_0'):
                with self.subTest(value=value):
                    with self.assertRaises(ValueError):
                        impl.parse_count(value)

        def test_bounds_and_long_zeros(self):
            self.assertEqual(impl.parse_count('1000'), 1000)
            for value, expected in (('0' * 5000, 0), ('0' * 5000 + '1', 1)):
                with self.subTest(length=len(value)):
                    try:
                        parsed = impl.parse_count(value)
                    except ValueError as exc:
                        self.fail(f'valid long-zero input rejected: {exc}')
                    self.assertEqual(parsed, expected)
            for value in ('1001', '0' * 5000 + '1001', '9' * 5000):
                with self.subTest(value=value):
                    with self.assertRaises(ValueError):
                        impl.parse_count(value)

        def test_types(self):
            for value in (None, True, 3, 1.5, b'2'):
                with self.subTest(value=value):
                    with self.assertRaises(ValueError):
                        impl.parse_count(value)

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
