"""Offline, manual agent handoff and submission intake; never executes candidates."""
import argparse
import json
from pathlib import Path
import re
import secrets

import evaluation_engine as engine

PROVIDERS = ("codex", "gemini", "claude", "grok", "qwen", "ollama")
REQUEST_KEYS = {"schema_version", "provider", "task", "revision", "nonce",
                "original_sha256", "request_id"}
RESPONSE_KEYS = {"schema_version", "request_id", "provider", "task", "revision",
                 "original_sha256", "status", "model", "exposure", "repair_sha256",
                 "reported_exit_codes", "reported_log"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def hex_string(value, size):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{" + str(size) + "}", value) is not None


def encoded(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":"), allow_nan=False).encode("ascii")


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "Duplicate JSON key")
        result[key] = value
    return result


def parse_json(data):
    return json.loads(data, object_pairs_hook=unique_object,
                      parse_constant=lambda value: require(False, "Non-finite JSON value"))


def read_json(path):
    return parse_json(engine.read_regular(path))


def write_json(path, obj):
    with path.open("xb") as stream:
        stream.write(encoded(obj) + b"\n")


def request_id(request):
    return engine.digest(encoded({k: v for k, v in request.items() if k != "request_id"}))


def validate_request(request):
    require(isinstance(request, dict) and set(request) == REQUEST_KEYS, "Request fields")
    require(type(request["schema_version"]) is int and request["schema_version"] == 1, "Request schema")
    require(request["provider"] in PROVIDERS, "Unknown provider")
    task = request["task"]
    require(isinstance(task, str) and task.startswith("AGENT-") and task[6:] in engine.PINS, "Unknown task")
    require(request["revision"] == engine.REVISION, "Revision mismatch")
    require(hex_string(request["nonce"], 32), "Request nonce")
    require(request["original_sha256"] == dict(zip(engine.FILES, engine.PINS[task[6:]])), "Original hash mismatch")
    require(hex_string(request["request_id"], 64) and request["request_id"] == request_id(request), "Request ID mismatch")
    return request


def create_request(provider, task, output):
    require(provider in PROVIDERS, "Unknown provider")
    originals = engine.load_task(task)
    request = {"schema_version": 1, "provider": provider, "task": f"AGENT-{task}",
               "revision": engine.REVISION, "nonce": secrets.token_hex(16),
               "original_sha256": engine.hashes(originals)}
    request["request_id"] = request_id(request)
    validate_request(request)
    output.mkdir(mode=0o700, exist_ok=False)
    task_dir = output / "task"
    task_dir.mkdir(mode=0o700)
    engine.write_files(task_dir, originals)
    engine.verify_package(task, task_dir)
    write_json(output / "request.json", request)
    template = {k: request[k] for k in ("schema_version", "request_id", "provider",
                "task", "revision", "original_sha256")}
    template.update(status="NOT_TESTED", model=None, exposure="unknown",
                    repair_sha256=None, reported_exit_codes=None, reported_log=None)
    write_json(output / "response-template.json", template)
    return request


def validate_response(request, response, candidate):
    validate_request(request)
    require(isinstance(response, dict) and set(response) == RESPONSE_KEYS, "Response fields")
    require(type(response["schema_version"]) is int and response["schema_version"] == 1, "Response schema")
    for key in ("request_id", "provider", "task", "revision", "original_sha256"):
        require(response[key] == request[key], f"Response {key} mismatch")
    require(response["status"] in ("SUBMITTED", "NOT_TESTED"), "Submission status")
    model = response["model"]
    require(model is None or (isinstance(model, str) and 0 < len(model.strip()) <= 200
                              and len(model) <= 200), "Model metadata")
    require(response["exposure"] in ("known", "none_reported", "unknown"), "Exposure")
    codes = response["reported_exit_codes"]
    require(codes is None or (isinstance(codes, list) and len(codes) == 4
                              and all(type(c) is int and -255 <= c <= 255 for c in codes)), "Exit codes")
    log = response["reported_log"]
    require(log is None or (isinstance(log, str) and len(log) <= 16000), "Reported log")
    if response["status"] == "NOT_TESTED":
        require(candidate is None and response["repair_sha256"] is None
                and codes is None, "NOT_TESTED cannot contain a repair or exit codes")
    else:
        require(isinstance(candidate, bytes) and bool(candidate), "Candidate required")
        require(hex_string(response["repair_sha256"], 64)
                and engine.digest(candidate) == response["repair_sha256"], "Repair hash mismatch")
        require(response["repair_sha256"] != request["original_sha256"]["fixture.py"], "Unchanged starter")
    return response


def intake(request_path, response_path, candidate_path, output):
    request = read_json(request_path)
    response = read_json(response_path)
    candidate = None if candidate_path is None else engine.read_regular(candidate_path)
    validate_response(request, response, candidate)
    # Do not trust provider identity, execution claims, or code; preserve as data only.
    receipt = {"schema_version": 1, "request_id": request["request_id"],
               "provider": request["provider"], "task": request["task"],
               "revision": request["revision"], "status": response["status"],
               "repair_sha256": response["repair_sha256"],
               "request_sha256": engine.digest(encoded(request)),
               "response_sha256": engine.digest(encoded(response)),
               "request_file_sha256": engine.digest(encoded(request) + b"\n"),
               "response_file_sha256": engine.digest(encoded(response) + b"\n"),
               "provider_authenticated": False, "original_agent_trace_verified": False,
               "candidate_executed": False, "overall_score": None, "registry_updated": False,
               "next_step": "MANUAL_REVIEW_REQUIRED" if candidate is not None else "NOT_TESTED"}
    output.mkdir(mode=0o700, exist_ok=False)
    write_json(output / "request.json", request)
    write_json(output / "response.json", response)
    write_json(output / "receipt.json", receipt)
    if candidate is not None:
        engine.write_files(output, {"fixture.py": candidate})
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    issue = commands.add_parser("issue")
    issue.add_argument("provider", choices=PROVIDERS)
    issue.add_argument("task", choices=engine.PINS)
    issue.add_argument("output", type=Path)
    receive = commands.add_parser("intake")
    receive.add_argument("request", type=Path)
    receive.add_argument("response", type=Path)
    receive.add_argument("output", type=Path)
    receive.add_argument("--candidate", type=Path)
    commands.add_parser("providers")
    args = parser.parse_args()
    try:
        if args.command == "issue":
            result = create_request(args.provider, args.task, args.output)
        elif args.command == "intake":
            result = intake(args.request, args.response, args.candidate, args.output)
        else:
            result = {"providers": [{"id": p, "mode": "manual", "live_connected": False}
                                    for p in PROVIDERS]}
        print(json.dumps(result, indent=2, ensure_ascii=True))
        return 0
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as exc:
        parser.exit(2, f"Exchange error: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
