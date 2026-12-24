"""One-shot, explicitly enabled loopback Ollama adapter; no cloud provider calls."""
import argparse
import http.client
from pathlib import Path
import re
import tempfile
import time

import agent_exchange as exchange
import evaluation_engine as engine

HOST = "127.0.0.1"
PORT = 11434
TIMEOUT = 120
MAX_RESPONSE = 512 * 1024
MAX_TOKENS = 2048


def require(condition, message):
    exchange.require(condition, message)


def validate_policy(provider, model, digest, budget_cents, local_only):
    require(type(budget_cents) is int and budget_cents == 0, "Paid calls disabled; budget must be zero")
    require(provider == "ollama", "Cloud adapters disabled; use manual exchange")
    require(local_only is True, "Explicit offline local-server attestation required")
    require(isinstance(model, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,80}:[a-zA-Z0-9][a-zA-Z0-9_.-]{0,80}", model),
            "Explicit local model name and tag required")
    require("cloud" not in model.lower() and "remote" not in model.lower(), "Cloud model names forbidden")
    require(exchange.hex_string(digest, 64), "Pin installed model SHA-256")


def api(method, path, payload=None):
    require((method, path) in (("GET", "/api/tags"), ("POST", "/api/generate")), "Endpoint blocked")
    connection = http.client.HTTPConnection(HOST, PORT, timeout=TIMEOUT)
    try:
        body = None if payload is None else exchange.encoded(payload)
        connection.request(method, path, body=body, headers={"Content-Type": "application/json",
                                                             "Connection": "close"})
        response = connection.getresponse()
        require(response.status == 200, f"Local API HTTP {response.status}; no retry")
        # No redirects, proxies, authorization, configurable URLs or downloads.
        data = response.read(MAX_RESPONSE + 1)
        require(len(data) <= MAX_RESPONSE, "Local API output exceeds limit")
        result = exchange.parse_json(data)
        require(isinstance(result, dict), "Local API object required")
        return result
    finally:
        connection.close()


def verify_model(model, digest):
    result = api("GET", "/api/tags")
    models = result.get("models")
    require(isinstance(models, list), "Invalid local model inventory")
    matches = [row for row in models if isinstance(row, dict) and row.get("name") == model]
    require(len(matches) == 1, "Model not uniquely installed; no download attempted")
    row = matches[0]
    require(row.get("digest") == digest, "Installed model digest mismatch")
    require(not row.get("remote_host") and not row.get("remote_model"), "Remote model forbidden")


def prepare_prompt(request):
    originals = engine.load_task(request["task"][6:])
    require(engine.hashes(originals) == request["original_sha256"], "Task fingerprint mismatch")
    return ("Repair only fixture.py to satisfy the public contract. "
            "Return a JSON object with exactly one field, fixture_py, containing the complete "
            "repaired Python source as a string. Do not claim to execute tests. "
            "No tools, network or other files.\n" +
            exchange.encoded({name: data.decode("utf-8") for name, data in originals.items()}).decode("ascii"))


def decode_candidate(reply, model):
    require(reply.get("done") is True and reply.get("done_reason") == "stop", "Incomplete generation")
    require(reply.get("model") == model, "Response model mismatch")
    require(not reply.get("remote_host") and not reply.get("remote_model"), "Remote response forbidden")
    text = reply.get("response")
    require(isinstance(text, str) and len(text) <= engine.LIMIT, "Invalid response text")
    obj = exchange.parse_json(text)
    require(isinstance(obj, dict) and set(obj) == {"fixture_py"}, "Expected one fixture_py field")
    require(isinstance(obj["fixture_py"], str), "Expected Python source string")
    candidate = obj["fixture_py"].encode("utf-8")
    require(0 < len(candidate) <= engine.LIMIT, "Invalid candidate size")
    return candidate


def generate(request_path, output, model, digest, *, budget_cents=0, local_only=False):
    request = exchange.validate_request(exchange.read_json(request_path))
    validate_policy(request["provider"], model, digest, budget_cents, local_only)
    prompt = prepare_prompt(request)
    # Reserve this attempt directory before any API request. No automatic retries.
    output.mkdir(mode=0o700, exist_ok=False)
    exchange.write_json(output / "attempt.json", {"request_id": request["request_id"],
                         "model": model, "model_digest": digest, "budget_cents": 0,
                         "state": "STARTED"})
    start = time.monotonic()
    try:
        verify_model(model, digest)
        payload = {"model": model, "prompt": prompt, "stream": False,
                   "format": {"type": "object", "properties": {"fixture_py": {"type": "string"}},
                              "required": ["fixture_py"], "additionalProperties": False},
                   "options": {"temperature": 0, "num_predict": MAX_TOKENS}, "keep_alive": 0}
        reply = api("POST", "/api/generate", payload)
        candidate = decode_candidate(reply, model)
        verify_model(model, digest)
        response = {k: request[k] for k in ("schema_version", "request_id", "provider",
                    "task", "revision", "original_sha256")}
        response.update(status="SUBMITTED", model=model, exposure="unknown",
                        repair_sha256=engine.digest(candidate), reported_exit_codes=None,
                        reported_log=None)
        exchange.validate_response(request, response, candidate)
        with tempfile.TemporaryDirectory(prefix="ali-intake-") as temp:
            base = Path(temp)
            exchange.write_json(base / "request.json", request)
            exchange.write_json(base / "response.json", response)
            engine.write_files(base, {"fixture.py": candidate})
            receipt = exchange.intake(base / "request.json", base / "response.json",
                                      base / "fixture.py", output / "received")
        report = {"request_id": request["request_id"], "state": "RECEIVED",
                  "model": model, "model_digest": digest, "elapsed_seconds": round(time.monotonic()-start, 6),
                  "receipt": receipt, "provider_cost_verified": False, "paid_api_enabled": False,
                  "candidate_executed": False, "overall_score": None, "registry_updated": False}
    except (OSError, ValueError, TypeError, KeyError, RecursionError, http.client.HTTPException) as exc:
        report = {"request_id": request["request_id"], "state": "ERROR",
                  "error_type": type(exc).__name__, "elapsed_seconds": round(time.monotonic()-start, 6),
                  "provider_cost_verified": False, "paid_api_enabled": False,
                  "candidate_executed": False, "overall_score": None, "registry_updated": False}
    exchange.write_json(output / "result.json", report)
    return report


def providers():
    return [{"provider": p, "mode": "opt_in_loopback" if p == "ollama" else "manual_only",
             "live_verified": False, "paid_api_enabled": False} for p in exchange.PROVIDERS]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("providers")
    run = sub.add_parser("generate")
    run.add_argument("request", type=Path)
    run.add_argument("output", type=Path)
    run.add_argument("--model", required=True)
    run.add_argument("--model-digest", required=True)
    run.add_argument("--budget-cents", type=int, default=0)
    run.add_argument("--local-only", action="store_true",
                     help="Attest trusted local Ollama server, cloud disabled and outbound network blocked")
    args = parser.parse_args()
    try:
        report = providers() if args.command == "providers" else generate(
            args.request, args.output, args.model, args.model_digest,
            budget_cents=args.budget_cents, local_only=args.local_only)
        print(exchange.encoded(report).decode("ascii"))
        return 1 if isinstance(report, dict) and report.get("state") == "ERROR" else 0
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as exc:
        parser.exit(2, f"Connector error: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
