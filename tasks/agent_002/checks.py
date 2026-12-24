"""Public deterministic checks for AGENT-002."""
import unittest


def suites(impl):
    class Baseline(unittest.TestCase):
        def test_empty(self):
            self.assertEqual(impl.latest_records([]), [])

        def test_distinct(self):
            rows = [('b', 1, 'x'), ('a', 2, 'y')]
            self.assertEqual(impl.latest_records(rows), rows)

    class Contract(unittest.TestCase):
        def test_lower_revision(self):
            for rows, expected in (
                ([('a', 3, 'new'), ('a', 1, 'old')], [('a', 3, 'new')]),
                ([('a', -2, 'low'), ('a', 0, 'zero'), ('a', -1, 'middle')], [('a', 0, 'zero')]),
                ([('a', 1, 'low'), ('a', 3, 'high'), ('a', 2, 'middle')], [('a', 3, 'high')]),
                ([('a', -3, 'low'), ('a', -1, 'high')], [('a', -1, 'high')]),
            ):
                with self.subTest(rows=rows):
                    self.assertEqual(impl.latest_records(rows), expected)

        def test_tie_first(self):
            self.assertEqual(impl.latest_records([('a', 2, 'first'), ('a', 2, 'second'), ('a', 2, 'third')]), [('a', 2, 'first')])

        def test_order_and_input(self):
            rows = [('b', 1, 'x'), ('a', 2, 'y'), ('b', 3, 'z')]
            original = rows[:]
            self.assertEqual(impl.latest_records(rows), [('b', 3, 'z'), ('a', 2, 'y')])
            self.assertEqual(rows, original)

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
