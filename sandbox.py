"""Synthetic ranking fixture. No dependencies, network, credentials or production data."""
import unittest


def top_moves(rows, limit=3):
    if limit < 0:
        raise ValueError('limit must be non-negative')
    return sorted(rows, key=lambda row: (-abs(row[1]), row[0]))[:limit]


class BaselineTests(unittest.TestCase):
    def test_both_directions(self):
        rows = [('AAA', 2), ('BBB', -8), ('CCC', 5), ('DDD', 1)]
        self.assertEqual(top_moves(rows), [('BBB', -8), ('CCC', 5), ('AAA', 2)])

    def test_deterministic_ties(self):
        self.assertEqual(top_moves([('Z', -4), ('A', 4)], 1), [('A', 4)])

    def test_empty(self):
        self.assertEqual(top_moves([]), [])

    def test_negative_limit(self):
        with self.assertRaises(ValueError):
            top_moves([('A', 4)], -1)

    def test_zero_limit(self):
        self.assertEqual(top_moves([('A', 4)], 0), [])


if __name__ == '__main__':
    unittest.main(verbosity=2)
