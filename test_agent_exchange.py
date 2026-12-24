import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import agent_exchange as ex
import evaluation_engine as engine


class ExchangeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.package = self.root / "package"
        self.request = ex.create_request("codex", "002", self.package)
        self.template = ex.read_json(self.package / "response-template.json")
        self.candidate = self.root / "candidate.py"
        self.candidate.write_bytes(b"raise RuntimeError('must never execute')\n")
        self.response = dict(self.template, status="SUBMITTED",
                             repair_sha256=engine.digest(self.candidate.read_bytes()))
        self.response_path = self.root / "response.json"
        self.response_path.write_text(json.dumps(self.response), encoding="utf-8")

    def test_all_providers(self):
        for provider in ex.PROVIDERS:
            with self.subTest(provider=provider):
                out = self.root / provider
                request = ex.create_request(provider, "003", out)
                self.assertEqual(request["provider"], provider)
                self.assertEqual(set(p.name for p in (out / "task").iterdir()), set(engine.FILES))
                self.assertEqual(set(p.name for p in out.iterdir()),
                                 {"task", "request.json", "response-template.json"})
        self.assertNotEqual(self.request["request_id"],
                            ex.create_request("codex", "002", self.root / "other")["request_id"])
        with self.assertRaises(FileExistsError):
            ex.create_request("codex", "002", self.package)

    def test_intake_never_executes(self):
        out = self.root / "received"
        receipt = ex.intake(self.package / "request.json", self.response_path, self.candidate, out)
        self.assertEqual((out / "fixture.py").read_bytes(), self.candidate.read_bytes())
        self.assertEqual(receipt["next_step"], "MANUAL_REVIEW_REQUIRED")
        for key in ("provider_authenticated", "original_agent_trace_verified", "candidate_executed", "registry_updated"):
            self.assertIs(receipt[key], False)
        self.assertIsNone(receipt["overall_score"])
        with self.assertRaises(FileExistsError):
            ex.intake(self.package / "request.json", self.response_path, self.candidate, out)

    def test_not_tested(self):
        self.response_path.write_text(json.dumps(self.template))
        out = self.root / "not-tested"
        receipt = ex.intake(self.package / "request.json", self.response_path, None, out)
        self.assertEqual(receipt["next_step"], "NOT_TESTED")
        self.assertFalse((out / "fixture.py").exists())
        with self.assertRaises(ValueError):
            ex.validate_response(self.request, self.template, self.candidate.read_bytes())

    def test_response_binding(self):
        for key, value in (("provider", "grok"), ("task", "AGENT-003"), ("request_id", "a" * 64),
                           ("revision", "a" * 40), ("schema_version", True),
                           ("original_sha256", {}), ("repair_sha256", "a" * 64)):
            with self.subTest(key=key):
                with self.assertRaises(ValueError):
                    ex.validate_response(self.request, dict(self.response, **{key: value}),
                                         self.candidate.read_bytes())

    def test_request_tampering(self):
        changed = dict(self.request, provider="grok")
        with self.assertRaises(ValueError):
            ex.validate_request(changed)
        changed = copy.deepcopy(self.request)
        changed["original_sha256"]["checks.py"] = "a" * 64
        changed["request_id"] = ex.request_id(changed)
        with self.assertRaises(ValueError):
            ex.validate_request(changed)

    def test_invalid_metadata_and_unchanged(self):
        for key, value in (("status", "PASS"), ("exposure", "blind"), ("model", 1),
                           ("reported_exit_codes", [0, 1, 0, True]),
                           ("reported_log", "x" * 16001), ("path", "../x")):
            with self.subTest(key=key):
                with self.assertRaises(ValueError):
                    ex.validate_response(self.request, dict(self.response, **{key: value}),
                                         self.candidate.read_bytes())
        starter = engine.load_task("002")["fixture.py"]
        with self.assertRaises(ValueError):
            ex.validate_response(self.request, dict(self.response, repair_sha256=engine.digest(starter)), starter)

    def test_invalid_input_no_output(self):
        self.candidate.write_bytes(b"changed")
        out = self.root / "rejected"
        with self.assertRaises(ValueError):
            ex.intake(self.package / "request.json", self.response_path, self.candidate, out)
        self.assertFalse(out.exists())
        self.response_path.write_text('{"status":"SUBMITTED","status":"NOT_TESTED"}')
        with self.assertRaises(ValueError):
            ex.read_json(self.response_path)

    def test_cli(self):
        script = str(engine.ROOT / "agent_exchange.py")
        def call(*args):
            return subprocess.run([sys.executable, script, *args], capture_output=True,
                                  text=True, timeout=20, check=False)
        p = call("providers")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(all(not r["live_connected"] for r in json.loads(p.stdout)["providers"]))
        self.assertEqual(call("issue", "gemini", "004", str(self.root / "cli")).returncode, 0)
        args = ("intake", str(self.package / "request.json"), str(self.response_path),
                str(self.root / "cli-received"), "--candidate", str(self.candidate))
        self.assertEqual(call(*args).returncode, 0)
        self.assertEqual(call(*args).returncode, 2)


if __name__ == "__main__":
    unittest.main()
