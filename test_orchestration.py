import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import agent_exchange as exchange
import evaluation_engine as engine
import orchestrator as queue
import secure_runner as runner

IMAGE = "sha256:" + "a" * 64


def completed(code=0, output=""):
    return subprocess.CompletedProcess([], code, stdout=output, stderr="")


class OrchestrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.ledger = self.root / "jobs.sqlite3"
        self.package = self.root / "package"
        self.request = exchange.create_request("codex", "002", self.package)
        self.candidate = engine.ROOT / "reference/agent_002.py"
        response = exchange.read_json(self.package / "response-template.json")
        response.update(status="SUBMITTED", repair_sha256=engine.digest(self.candidate.read_bytes()))
        self.response = self.root / "response.json"
        exchange.write_json(self.response, response)
        self.received = self.root / "received"
        exchange.intake(self.package / "request.json", self.response, self.candidate, self.received)

    def test_exact_receipt_hashes_and_legacy(self):
        receipt_path = self.received / "receipt.json"
        receipt = exchange.read_json(receipt_path)
        for kind in ("request", "response"):
            self.assertEqual(receipt[kind + "_file_sha256"],
                             engine.digest((self.received / (kind + ".json")).read_bytes()))
            receipt.pop(kind + "_file_sha256")
        receipt_path.unlink()
        exchange.write_json(receipt_path, receipt)
        self.assertEqual(queue.enqueue(self.ledger, self.received)["state"], "QUEUED")

    def test_nonfinite_json(self):
        for token in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(token=token), self.assertRaises(ValueError):
                exchange.parse_json(("{\"value\":" + token + "}").encode())

    def test_queue_duplicate_and_review_gate(self):
        ident = queue.enqueue(self.ledger, self.received)["request_id"]
        with self.assertRaises(ValueError):
            queue.enqueue(self.ledger, self.received)
        with patch.object(runner, "replay") as run:
            with self.assertRaises(ValueError):
                queue.run(self.ledger, self.received, IMAGE)
            run.assert_not_called()
        self.assertEqual(queue.status(self.ledger)[0]["state"], "QUEUED")
        self.assertEqual(queue.status(self.ledger)[0]["request_id"], ident)

    def test_receipt_and_candidate_tampering(self):
        fixture = self.received / "fixture.py"
        original = fixture.read_bytes()
        fixture.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            queue.enqueue(self.ledger, self.received)
        fixture.write_bytes(original)
        receipt = self.received / "receipt.json"
        data = exchange.read_json(receipt)
        data["provider_authenticated"] = True
        receipt.unlink()
        exchange.write_json(receipt, data)
        with self.assertRaises(ValueError):
            queue.enqueue(self.ledger, self.received)
        self.assertFalse(self.ledger.exists())

    def test_claim_and_report(self):
        ident = queue.enqueue(self.ledger, self.received)["request_id"]
        result = {"functional_verdict": "PASS", "overall_score": None, "registry_updated": False}
        with patch.object(runner, "replay", return_value=result) as run:
            report = queue.run(self.ledger, self.received, IMAGE, reviewed=True)
            self.assertEqual(report, queue.report_for(self.ledger, ident))
            run.assert_called_once_with("002", self.candidate.read_bytes(), IMAGE, reviewed=True)
            with self.assertRaises(ValueError):
                queue.run(self.ledger, self.received, IMAGE, reviewed=True)
        self.assertEqual(queue.status(self.ledger)[0]["state"], "DONE")
        self.assertIsNone(report["overall_score"])

    def test_runner_error_consumes_claim(self):
        ident = queue.enqueue(self.ledger, self.received)["request_id"]
        with patch.object(runner, "replay", side_effect=OSError("unavailable")):
            report = queue.run(self.ledger, self.received, IMAGE, reviewed=True)
        self.assertEqual(report["functional_verdict"], "NOT_TESTED")
        self.assertEqual(queue.status(self.ledger)[0]["state"], "ERROR")
        self.assertEqual(queue.report_for(self.ledger, ident), report)

    def test_docker_policy(self):
        args = runner.create_args("ali-replay-" + "b" * 32, self.root, IMAGE, "baseline")
        for flag, value in (("--pull", "never"), ("--network", "none"),
                            ("--cap-drop", "ALL"), ("--user", "65534:65534"),
                            ("--pids-limit", "32"), ("--memory", "128m"),
                            ("--memory-swap", "128m"), ("--cpus", "0.5"),
                            ("--log-driver", "none"), ("--ipc", "none")):
            self.assertEqual(args[args.index(flag) + 1], value)
        self.assertIn("--read-only", args)
        self.assertIn("no-new-privileges=true", args)
        self.assertTrue(args[args.index("--mount") + 1].endswith("target=/task,readonly"))
        self.assertNotIn("--privileged", args)
        with self.assertRaises(ValueError):
            runner.validate_image("python:latest")
        with self.assertRaises(ValueError):
            runner.create_args("ali-replay-" + "b" * 32, self.root, IMAGE, "other")

    def test_container_lifecycle(self):
        capture = {"attach_code": 0, "timed_out": False, "output_truncated": False,
                   "log": "Ran 2 tests in 0s\nOK\n"}
        with patch.object(runner, "control", side_effect=[completed(), completed(0, "exited 0 false"), completed()]) as control:
            with patch.object(runner, "attached", return_value=capture):
                result = runner.run_container(["docker"], self.root, IMAGE, "baseline")
        self.assertTrue(result["infrastructure_ok"])
        self.assertTrue(result["cleanup_ok"])
        self.assertEqual(result["exit_code"], 0)
        self.assertEqual(control.call_args.args[1:4], ("rm", "-f", "-v"))

    def test_container_failure_and_cleanup(self):
        capture = {"attach_code": -9, "timed_out": True, "output_truncated": False, "log": ""}
        with patch.object(runner, "control", side_effect=[completed(), completed(1)]) as control:
            with patch.object(runner, "attached", return_value=capture):
                result = runner.run_container(["docker"], self.root, IMAGE, "baseline")
        self.assertFalse(result["infrastructure_ok"])
        self.assertFalse(result["cleanup_ok"])
        self.assertTrue(result["timed_out"])
        self.assertEqual(control.call_count, 2)

    def test_pinned_image_gate(self):
        with patch.object(runner, "docker_prefix", return_value=["docker"]):
            with patch.object(runner, "control", return_value=completed(0, IMAGE + ' {"/data":{}}')):
                with patch.object(runner, "stage") as stage:
                    with self.assertRaises(ValueError):
                        runner.replay("002", self.candidate.read_bytes(), IMAGE, reviewed=True)
                    stage.assert_not_called()

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux pipe selector")
    def test_real_pipe_limit_and_timeout(self):
        with patch.object(engine, "LOG_LIMIT", 128):
            result = runner.attached([sys.executable, "-c", "print('x' * 1000)"], "unused")
        self.assertTrue(result["output_truncated"])
        self.assertLessEqual(len(result["log"]), 128)
        with patch.object(runner, "RUN_TIMEOUT", 0.2):
            result = runner.attached([sys.executable, "-c", "import time; time.sleep(5)"], "unused")
        self.assertTrue(result["timed_out"])

    def test_intake_to_existing_engine(self):
        report = engine.replay("002", self.received / "fixture.py", reviewed=True)
        self.assertEqual(report["functional_verdict"], "PASS")
        self.assertIsNone(report["overall_score"])


if __name__ == "__main__":
    unittest.main()
