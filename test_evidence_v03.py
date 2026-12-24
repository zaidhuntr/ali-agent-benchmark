import copy
import json
import tempfile
import unittest
from pathlib import Path
import evidence_v03 as ev


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ev.ROOT / "results/registry.json").read_text())
        self.canonical = self.data["canonical_hashes"]
        self.trial = copy.deepcopy(self.data["trials"][1])

    def test_registry(self):
        ev.validate(self.data)
        self.assertTrue(all(ev.score(t, self.canonical) is None for t in self.data["trials"]))

    def test_qwen_discrepancy(self):
        trial = next(t for t in self.data["trials"] if t["id"] == "qwen")
        self.assertFalse(ev.input_match(trial, self.canonical))

    def test_full_score_and_gates(self):
        t = self.trial
        t.update(original_trace_verified=True, heldout_passed=3, heldout_total=4)
        self.assertEqual(ev.score(t, self.canonical), 92.5)
        for field, value in (("exposure", "known"), ("original_trace_verified", False),
                             ("heldout_total", None)):
            changed = dict(t, **{field: value})
            self.assertIsNone(ev.score(changed, self.canonical))

    def test_duplicate_and_invalid_counts(self):
        self.data["trials"].append(copy.deepcopy(self.trial))
        with self.assertRaises(ValueError):
            ev.validate(self.data)
        self.data["trials"].pop()
        self.data["trials"][0]["public_total"] = True
        with self.assertRaises(ValueError):
            ev.validate(self.data)

    def test_fingerprint(self):
        ev.fingerprint(ev.ROOT / "tasks/agent_002", self.canonical)
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            for key, filename in ev.FILES.items():
                (directory / filename).write_bytes((ev.ROOT / "tasks/agent_002" / filename).read_bytes())
            (directory / "checks.py").write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                ev.fingerprint(directory, self.canonical)


if __name__ == "__main__":
    unittest.main()
