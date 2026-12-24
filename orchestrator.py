"""Local one-shot queue and evidence ledger for manually reviewed submissions."""
import argparse
import json
import os
from pathlib import Path
import sqlite3
import sys

import agent_exchange as exchange
import evaluation_engine as engine
import secure_runner as runner


def submission(directory):
    request_raw = engine.read_regular(directory / "request.json")
    response_raw = engine.read_regular(directory / "response.json")
    request = exchange.parse_json(request_raw)
    response = exchange.parse_json(response_raw)
    receipt = exchange.read_json(directory / "receipt.json")
    candidate = engine.read_regular(directory / "fixture.py")
    exchange.validate_response(request, response, candidate)
    exchange.require(response["status"] == "SUBMITTED", "Only submitted repairs enter queue")
    expected = {
        "schema_version": 1, "request_id": request["request_id"], "provider": request["provider"],
        "task": request["task"], "revision": request["revision"], "status": "SUBMITTED",
        "repair_sha256": response["repair_sha256"],
        "request_sha256": engine.digest(exchange.encoded(request)),
        "response_sha256": engine.digest(exchange.encoded(response)),
        "provider_authenticated": False, "original_agent_trace_verified": False,
        "candidate_executed": False, "overall_score": None, "registry_updated": False,
        "next_step": "MANUAL_REVIEW_REQUIRED"}
    # Accept legacy v0.5 receipts only if the files have the exact intake serialization.
    exchange.require(request_raw == exchange.encoded(request) + b"\n"
                     and response_raw == exchange.encoded(response) + b"\n", "Intake file bytes mismatch")
    if isinstance(receipt, dict) and ("request_file_sha256" in receipt or "response_file_sha256" in receipt):
        expected.update(request_file_sha256=engine.digest(request_raw),
                        response_file_sha256=engine.digest(response_raw))
    exchange.require(exchange.encoded(receipt) == exchange.encoded(expected), "Receipt mismatch")
    snapshot = engine.digest(exchange.encoded({"request": request, "response": response,
                                              "repair_sha256": engine.digest(candidate)}))
    return request, candidate, snapshot


def connect(path):
    # The ledger and its parent must be on a trusted local filesystem.
    if not path.exists():
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            os.close(fd)
        except FileExistsError:
            pass
    exchange.require(not path.is_symlink() and path.is_file(), "Invalid ledger path")
    connection = sqlite3.connect(path, timeout=5)
    try:
        connection.execute("""CREATE TABLE IF NOT EXISTS jobs (
            request_id TEXT PRIMARY KEY, snapshot TEXT NOT NULL, task TEXT NOT NULL,
            provider TEXT NOT NULL, state TEXT NOT NULL CHECK(state IN ('QUEUED','RUNNING','DONE','ERROR')),
            report TEXT)""")
        connection.commit()
        return connection
    except Exception:
        connection.close()
        raise


def enqueue(path, directory):
    request, _, snapshot = submission(directory)
    db = connect(path)
    try:
        with db:
            db.execute("INSERT INTO jobs VALUES (?, ?, ?, ?, 'QUEUED', NULL)",
                       (request["request_id"], snapshot, request["task"], request["provider"]))
    except sqlite3.IntegrityError as exc:
        raise ValueError("Request already registered; use a fresh request for a new trial") from exc
    finally:
        db.close()
    return {"request_id": request["request_id"], "state": "QUEUED"}


def run(path, directory, image, *, reviewed=False):
    exchange.require(reviewed is True, "Explicit manual review required")
    runner.validate_image(image)
    request, candidate, snapshot = submission(directory)
    ident = request["request_id"]
    db = connect(path)
    try:
        with db:
            cursor = db.execute("UPDATE jobs SET state='RUNNING' WHERE request_id=? AND snapshot=? AND state='QUEUED'",
                                (ident, snapshot))
            exchange.require(cursor.rowcount == 1, "Missing, changed, or already claimed request")
        try:
            report = runner.replay(request["task"][6:], candidate, image, reviewed=True)
            report.update(request_id=ident, provider=request["provider"], snapshot_sha256=snapshot)
            state = "DONE"
        except Exception as exc:
            # No automatic retries: a failed/ambiguous run needs operator inspection.
            report = {"request_id": ident, "error": type(exc).__name__, "functional_verdict": "NOT_TESTED",
                      "overall_score": None, "registry_updated": False}
            state = "ERROR"
        with db:
            db.execute("UPDATE jobs SET state=?, report=? WHERE request_id=? AND state='RUNNING'",
                       (state, exchange.encoded(report).decode("ascii"), ident))
        return report
    finally:
        db.close()


def status(path):
    db = connect(path)
    try:
        return [{"request_id": i, "task": t, "provider": p, "state": s}
                for i, t, p, s in db.execute("SELECT request_id,task,provider,state FROM jobs ORDER BY rowid")]
    finally:
        db.close()


def report_for(path, ident):
    exchange.require(exchange.hex_string(ident, 64), "Invalid request ID")
    db = connect(path)
    try:
        row = db.execute("SELECT report FROM jobs WHERE request_id=?", (ident,)).fetchone()
        exchange.require(row is not None and row[0] is not None, "No completed report")
        return json.loads(row[0])
    finally:
        db.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", required=True, type=Path)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status")
    queue = sub.add_parser("enqueue")
    queue.add_argument("submission", type=Path)
    execute = sub.add_parser("run")
    execute.add_argument("submission", type=Path)
    execute.add_argument("--image", required=True)
    execute.add_argument("--reviewed-code", action="store_true")
    report = sub.add_parser("report")
    report.add_argument("request_id")
    args = parser.parse_args()
    try:
        if args.command == "enqueue":
            result = enqueue(args.ledger, args.submission)
        elif args.command == "run":
            result = run(args.ledger, args.submission, args.image, reviewed=args.reviewed_code)
        elif args.command == "report":
            result = report_for(args.ledger, args.request_id)
        else:
            result = status(args.ledger)
        print(json.dumps(result, indent=2, ensure_ascii=True))
        if args.command == "run" and result.get("functional_verdict") != "PASS":
            return 1
        return 0
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error, RecursionError) as exc:
        parser.exit(2, f"Orchestration error: {exc}\n")


if __name__ == "__main__":
    sys.exit(main())
