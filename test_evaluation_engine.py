import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import evaluation_engine as engine


class EngineTests(unittest.TestCase):
    def test_package_all_tasks(self):
        with tempfile.TemporaryDirectory() as temp:
            for task in engine.PINS:
                with self.subTest(task=task):
                    out = Path(temp) / task
                    manifest = engine.prepare(task, out)
                    self.assertEqual(set(p.name for p in out.iterdir()), set(engine.FILES))
                    self.assertEqual(manifest["sha256"], engine.hashes(engine.load_task(task)))
                    with self.assertRaises(FileExistsError):
                        engine.prepare(task, out)

    def test_tampered_input(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            dest = root / "tasks/agent_002"
            dest.mkdir(parents=True)
            engine.write_files(dest, engine.load_task("002"))
            (dest / "checks.py").write_bytes(b"modified")
            with self.assertRaisesRegex(ValueError, "Pinned blob mismatch"):
                engine.prepare("002", root / "out", root)
            self.assertFalse((root / "out").exists())

    def test_review_required(self):
        with self.assertRaisesRegex(ValueError, "Execution refused"):
            engine.replay("002", Path("not-read.py"))
        with self.assertRaises(ValueError):
            engine.replay("002", Path("not-read.py"), reviewed=1)

    def test_known_references(self):
        for task in engine.PINS:
            with self.subTest(task=task):
                report = engine.replay(task, engine.ROOT / "reference" / f"agent_{task}.py", reviewed=True)
                self.assertEqual(report["functional_verdict"], "PASS")
                self.assertEqual([x["exit_code"] for x in report["before"]], [0, 1])
                self.assertEqual([x["exit_code"] for x in report["after"]], [0, 0])
                self.assertTrue(report["staged_files_unchanged"])
                self.assertIsNone(report["overall_score"])
                self.assertFalse(report["original_agent_trace_verified"])
                self.assertFalse(report["registry_updated"])

    def test_unchanged_starter_fails(self):
        report = engine.replay("002", engine.ROOT / "tasks/agent_002/fixture.py", reviewed=True)
        self.assertEqual(report["functional_verdict"], "FAIL")

    def test_summary_and_timeout_gate(self):
        good = {"timed_out": False, "exit_code": 0, "log": "Ran 2 tests in 0.0s\nOK\n"}
        self.assertTrue(engine.expected_result(good, 2, True))
        for changed in (dict(good, timed_out=True), dict(good, log="OK"),
                        dict(good, log=good["log"] + "skipped=1"), dict(good, exit_code=1)):
            self.assertFalse(engine.expected_result(changed, 2, True))

    def test_scores_cli(self):
        p = subprocess.run([sys.executable, str(engine.ROOT / "evaluation_engine.py"), "scores"],
                           capture_output=True, text=True, timeout=20, check=True)
        report = json.loads(p.stdout)
        self.assertFalse(report["registry_updated"])
        self.assertTrue(report["scores"])
        self.assertTrue(all(row["overall_score"] is None for row in report["scores"]))


if __name__ == "__main__":
    unittest.main()
