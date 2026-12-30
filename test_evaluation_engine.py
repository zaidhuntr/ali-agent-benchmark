import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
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
                    verified = engine.verify_package(task, out)
                    self.assertTrue(verified["reference_free"])
                    with self.assertRaises(FileExistsError):
                        engine.prepare(task, out)

    def test_package_rejects_extra_tampered_or_missing_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            package = root / "package"
            engine.prepare("002", package)

            (package / "extra.txt").write_text("reference", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Package files mismatch"):
                engine.verify_package("002", package)
            (package / "extra.txt").unlink()

            (package / "TASK.md").write_text("tampered", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Package SHA-256 mismatch"):
                engine.verify_package("002", package)
            (package / "TASK.md").unlink()
            with self.assertRaisesRegex(ValueError, "Package files mismatch"):
                engine.verify_package("002", package)

    def test_tampered_input(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            dest = root / "tasks/agent_002"
            dest.mkdir(parents=True)
            engine.write_files(dest, engine.load_task("002"))
            (dest / "checks.py").write_bytes(b"modified")
            with self.assertRaisesRegex(ValueError, "Pinned SHA-256 mismatch"):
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
        good = {"timed_out": False, "output_truncated": False, "exit_code": 0, "log": "Ran 2 tests in 0.0s\nOK\n"}
        self.assertTrue(engine.expected_result(good, 2, True))
        for changed in (dict(good, timed_out=True), dict(good, output_truncated=True), dict(good, log="OK"),
                        dict(good, log=good["log"] + "skipped=1"), dict(good, exit_code=1)):
            self.assertFalse(engine.expected_result(changed, 2, True))

    def test_staged_tampering(self):
        reference = (engine.ROOT / "reference/agent_002.py").read_bytes()
        with tempfile.TemporaryDirectory() as temp:
            candidate = Path(temp) / "candidate.py"
            for suffix in (
                b"\nfrom pathlib import Path\nPath('TASK.md').write_text('changed')\n",
                b"\nfrom pathlib import Path\nPath('extra.txt').write_text('extra')\n",
            ):
                with self.subTest(suffix=suffix):
                    candidate.write_bytes(reference + suffix)
                    report = engine.replay("002", candidate, reviewed=True)
                    self.assertEqual(report["functional_verdict"], "FAIL")
                    self.assertFalse(report["staged_files_unchanged"])
                    self.assertEqual([x["exit_code"] for x in report["after"]], [0, 0])

    def test_fresh_staging_and_site_flag(self):
        seen = []
        original = engine.run_check

        def inspect(directory, mode):
            self.assertNotIn(directory, seen)
            self.assertEqual(set(p.name for p in directory.iterdir()), set(engine.FILES))
            seen.append(directory)
            return original(directory, mode)

        with patch.object(engine, "run_check", side_effect=inspect):
            report = engine.replay("002", engine.ROOT / "reference/agent_002.py", reviewed=True)
        self.assertEqual(report["functional_verdict"], "PASS")
        self.assertEqual(len(seen), 4)
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            (directory / "checks.py").write_text(
                "import sys\nassert sys.flags.no_user_site == 1\n", encoding="utf-8")
            self.assertEqual(engine.run_check(directory, "baseline")["exit_code"], 0)

    def test_regular_file_limits(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            target = directory / "target.py"
            target.write_bytes(b"x" * engine.LIMIT)
            self.assertEqual(len(engine.read_regular(target)), engine.LIMIT)
            target.write_bytes(b"x" * (engine.LIMIT + 1))
            with self.assertRaisesRegex(ValueError, "Input too large"):
                engine.read_regular(target)
            with self.assertRaisesRegex(ValueError, "Not a regular"):
                engine.read_regular(directory)

    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            target = directory / "target.py"
            target.write_bytes(b"x")
            link = directory / "link.py"
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("Host cannot create symlinks")
            with self.assertRaisesRegex(ValueError, "Not a regular"):
                engine.read_regular(link)

    def test_output_limit_and_real_timeout(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            checks = directory / "checks.py"
            checks.write_text(f"print('x' * {engine.LOG_LIMIT + 1})", encoding="utf-8")
            result = engine.run_check(directory, "baseline")
            self.assertTrue(result["output_truncated"])
            self.assertLessEqual(len(result["log"]), engine.LOG_LIMIT)
            self.assertFalse(engine.expected_result(result, 2, True))
            checks.write_text("import time\ntime.sleep(5)\n", encoding="utf-8")
            with patch.object(engine, "TIMEOUT", 0.2):
                result = engine.run_check(directory, "baseline")
            self.assertTrue(result["timed_out"])
            self.assertIsNone(result["exit_code"])
            self.assertFalse(engine.expected_result(result, 2, True))

    def test_cli_exit_codes(self):
        def call(*args):
            return subprocess.run([sys.executable, str(engine.ROOT / "evaluation_engine.py"), *args],
                                  capture_output=True, text=True, timeout=90, check=False)
        with tempfile.TemporaryDirectory() as temp:
            output = str(Path(temp) / "out")
            p = call("prepare", "002", output)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertEqual(set(json.loads(p.stdout)["files"]), set(engine.FILES))
            p = call("verify-package", "002", output)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertTrue(json.loads(p.stdout)["reference_free"])
            (Path(output) / "extra.txt").write_text("exposure", encoding="utf-8")
            self.assertEqual(call("verify-package", "002", output).returncode, 2)
            self.assertEqual(call("prepare", "002", output).returncode, 2)
        reference = str(engine.ROOT / "reference/agent_002.py")
        starter = str(engine.ROOT / "tasks/agent_002/fixture.py")
        for candidate, flags, expected in (
            (reference, ["--reviewed-code"], 0),
            (starter, ["--reviewed-code"], 1),
            (reference, [], 2),
        ):
            with self.subTest(expected=expected):
                p = call("replay", "002", candidate, *flags)
                self.assertEqual(p.returncode, expected, p.stderr)
                if expected in (0, 1):
                    self.assertEqual(json.loads(p.stdout)["functional_verdict"],
                                     "PASS" if expected == 0 else "FAIL")

    def test_scores_cli(self):
        p = subprocess.run([sys.executable, str(engine.ROOT / "evaluation_engine.py"), "scores"],
                           capture_output=True, text=True, timeout=20, check=True)
        report = json.loads(p.stdout)
        self.assertFalse(report["registry_updated"])
        self.assertTrue(report["scores"])
        self.assertTrue(all(row["overall_score"] is None for row in report["scores"]))


if __name__ == "__main__":
    unittest.main()
