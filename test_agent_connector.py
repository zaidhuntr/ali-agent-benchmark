import http.client
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, MagicMock
import agent_connector as connector
import agent_exchange as exchange
import evaluation_engine as engine

MODEL = "localmodel:7b"
DIGEST = "a" * 64


class ConnectorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.request = exchange.create_request("ollama", "002", self.root / "package")
        self.path = self.root / "package/request.json"
        self.out = self.root / "attempt"
        self.candidate = (engine.ROOT / "reference/agent_002.py").read_text(encoding="utf-8")
        self.inventory = {"models": [{"name": MODEL, "digest": DIGEST}]}
        self.reply = {"model": MODEL, "done": True, "done_reason": "stop",
                      "response": json.dumps({"fixture_py": self.candidate})}

    def generate(self, **kwargs):
        return connector.generate(self.path, self.out, MODEL, DIGEST, **kwargs)

    def test_policy_before_network(self):
        with patch.object(connector, "api") as api:
            for budget, local in ((0, False), (1, True), (-1, True), (True, True), (0, 1)):
                with self.subTest(budget=budget, local=local), self.assertRaises(ValueError):
                    self.generate(budget_cents=budget, local_only=local)
            for model in ("abc", "model:cloud", "model:remote", "https://example.org:123"):
                with self.subTest(model=model), self.assertRaises(ValueError):
                    connector.generate(self.path, self.out, model, DIGEST, local_only=True)
            with self.assertRaises(ValueError):
                connector.generate(self.path, self.out, MODEL, "bad", local_only=True)
            other = self.root / "other"
            exchange.create_request("codex", "002", other)
            with self.assertRaises(ValueError):
                connector.generate(other / "request.json", self.out, MODEL, DIGEST, local_only=True)
            api.assert_not_called()
        self.assertFalse(self.out.exists())

    def test_success_intake_not_execution(self):
        with patch.object(connector, "api", side_effect=[self.inventory, self.reply, self.inventory]) as api:
            report = self.generate(local_only=True)
        self.assertEqual(report["state"], "RECEIVED")
        self.assertFalse(report["candidate_executed"])
        self.assertFalse(report["receipt"]["provider_authenticated"])
        self.assertIsNone(report["overall_score"])
        self.assertFalse(report["registry_updated"])
        payload = api.call_args_list[1].args[2]
        self.assertFalse(payload["stream"])
        self.assertEqual(payload["options"]["num_predict"], connector.MAX_TOKENS)
        self.assertNotIn("tools", payload)
        self.assertEqual(api.call_count, 3)
        self.assertEqual((self.out / "received/fixture.py").read_text(), self.candidate)
        response = exchange.read_json(self.out / "received/response.json")
        self.assertIsNone(response["reported_exit_codes"])
        self.assertEqual(response["exposure"], "unknown")

    def test_missing_or_changed_model(self):
        for inventory in ({"models": []}, {"models": [{"name": MODEL, "digest": "b" * 64}]},
                          {"models": [{"name": MODEL, "digest": DIGEST, "remote_host": "host"}]}):
            with self.subTest(inventory=inventory):
                with patch.object(connector, "api", return_value=inventory) as api:
                    with self.assertRaises(ValueError):
                        connector.verify_model(MODEL, DIGEST)
                    api.assert_called_once_with("GET", "/api/tags")

    def test_output_validation(self):
        for value in (dict(self.reply, done=False), dict(self.reply, done_reason="length"),
                      dict(self.reply, model="other:7b"), dict(self.reply, remote_model="cloud"),
                      dict(self.reply, response='{"fixture_py":"x","fixture_py":"y"}'),
                      dict(self.reply, response='{"fixture_py": 1}')):
            with self.subTest(value=value), self.assertRaises(ValueError):
                connector.decode_candidate(value, MODEL)

    def test_failure_no_retry_or_intake(self):
        with patch.object(connector, "api", side_effect=OSError("offline")) as api:
            report = self.generate(local_only=True)
            self.assertEqual(report["state"], "ERROR")
            self.assertFalse((self.out / "received").exists())
            with self.assertRaises(FileExistsError):
                self.generate(local_only=True)
            api.assert_called_once()

    def test_inventory_change_after_generation(self):
        with patch.object(connector, "api", side_effect=[self.inventory, self.reply, {"models": []}]):
            report = self.generate(local_only=True)
        self.assertEqual(report["state"], "ERROR")
        self.assertFalse((self.out / "received").exists())

    def test_http_fixed_endpoint_and_bounds(self):
        with patch.object(http.client, "HTTPConnection") as factory:
            connection = factory.return_value
            response = connection.getresponse.return_value
            response.status = 200
            response.read.return_value = b'{"models":[]}'
            self.assertEqual(connector.api("GET", "/api/tags"), {"models": []})
            factory.assert_called_once_with("127.0.0.1", 11434, timeout=connector.TIMEOUT)
            response.read.assert_called_once_with(connector.MAX_RESPONSE + 1)
            connection.close.assert_called_once()
            response.status = 302
            with self.assertRaises(ValueError):
                connector.api("GET", "/api/tags")
            response.status = 200
            response.read.return_value = b"x" * (connector.MAX_RESPONSE + 1)
            with self.assertRaises(ValueError):
                connector.api("GET", "/api/tags")
            with self.assertRaises(ValueError):
                connector.api("POST", "/api/pull")
            self.assertEqual(factory.call_count, 3)

    def test_no_cloud_provider_enabled(self):
        for row in connector.providers():
            self.assertFalse(row["paid_api_enabled"])
            self.assertFalse(row["live_verified"])
            self.assertEqual(row["mode"], "opt_in_loopback" if row["provider"] == "ollama" else "manual_only")


if __name__ == "__main__":
    unittest.main()
