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
        t.update(original_trace_verified=True, heldout_passed=3, heldout_total=4,
                 heldout_suite_sha256="a" * 64)
        self.assertEqual(ev.score(t, self.canonical), 92.5)
        for field, value in (("exposure", "known"), ("exposure", "unknown"),
                             ("original_trace_verified", False), ("original_trace_verified", 1),
                             ("heldout_total", None), ("heldout_passed", None),
                             ("heldout_total", 0), ("heldout_passed", 5),
                             ("heldout_suite_sha256", None), ("heldout_suite_sha256", "invalid"),
                             ("replayed_public_passed", 2), ("public_total", 0)):
            changed = dict(t, **{field: value})
            with self.subTest(field=field, value=value):
                self.assertIsNone(ev.score(changed, self.canonical))
        for key in ("task", "checks", "starter"):
            changed = copy.deepcopy(t)
            changed["reported_hashes"][key] = "b" * 64
            with self.subTest(mismatched=key):
                self.assertIsNone(ev.score(changed, self.canonical))
        unchanged = copy.deepcopy(t)
        unchanged["reported_hashes"]["repair"] = self.canonical["starter"]
        self.assertIsNone(ev.score(unchanged, self.canonical))

    def test_heldout_provenance(self):
        t = self.data["trials"][1]
        t.update(heldout_passed=3, heldout_total=4)
        for value in (None, "", "z" * 64, "a" * 63, 123):
            t["heldout_suite_sha256"] = value
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    ev.validate(self.data)
        t.pop("heldout_suite_sha256")
        with self.assertRaises(ValueError):
            ev.validate(self.data)
        t["heldout_suite_sha256"] = "a" * 64
        ev.validate(self.data)
        t.update(heldout_passed=None, heldout_total=None)
        with self.assertRaises(ValueError):
            ev.validate(self.data)

    def test_registry_collections(self):
        for value in (None, "Claude", [""], ["  "], [1]):
            changed = dict(self.data, not_tested=value)
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    ev.validate(changed)
        for value in ([], None, {}):
            with self.subTest(trials=value):
                with self.assertRaises(ValueError):
                    ev.validate(dict(self.data, trials=value))
        ev.validate(dict(self.data, not_tested=[]))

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
