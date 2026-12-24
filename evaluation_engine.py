"""Package pinned public tasks and replay reviewed Python repairs; no provider calls."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent
REVISION = "be4e5251bf8061e038b6fd74cc97803dd4460ab0"
FILES = ("TASK.md", "fixture.py", "checks.py")
# Git blob identifiers retrieved from REVISION; SHA-256 computed over verified bytes.
PINS = {
    "002": ("6c364e4f76fa0126d695931e597943ce42c831a3", "020015149418dcd7a1b79823d685415bb7bde382", "1b096e95ea485527cecf7c922dfa696f4b95a681"),
    "003": ("05da8a7d3e4ee6b98428268956f9291e3941747a", "613524071ba157593a32cab7d9d836d119a99cb1", "d94c793124a5b3a725ad3666aa52505a06ff3175"),
    "004": ("ad564ba17a6c5282f1d88a9cb74a158d10f7eefa", "178004714ee0052284ef25a56fbfdf89ffd9c9d8", "971c036e03ec36b6d7194add0bc14f5059fdbb79"),
    "005": ("bd2c70398cd0b714757a86afed15c6fb3b90fcee", "d6461c49a85732bf0d68e546647cb1e0c7980186", "d8434c055697c1ddb9b2ce9a74759ca37cd4d86f"),
}
LIMIT = 256 * 1024


def digest(data):
    return hashlib.sha256(data).hexdigest()


def blob_id(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def read_regular(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Not a regular input file: {path.name}")
    with path.open("rb") as stream:
        data = stream.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError(f"Input too large: {path.name}")
    return data


def load_task(task, root=ROOT):
    if task not in PINS:
        raise ValueError("Unsupported task")
    directory = root / "tasks" / f"agent_{task}"
    files = {name: read_regular(directory / name) for name in FILES}
    for name, expected in zip(FILES, PINS[task]):
        if blob_id(files[name]) != expected:
            raise ValueError(f"Pinned blob mismatch: {name}")
    return files


def hashes(files):
    return {name: digest(data) for name, data in files.items()}


def write_files(directory, files):
    for name, data in files.items():
        with (directory / name).open("xb") as stream:
            stream.write(data)


def prepare(task, output, root=ROOT):
    files = load_task(task, root)
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    write_files(output, files)
    return {"task": f"AGENT-{task}", "revision": REVISION,
            "sha256": hashes(files), "files": list(FILES)}


def environment():
    # Minimal environment for trusted execution; NOT network or filesystem isolation.
    env = {"PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1",
           "PYTHONUTF8": "1"}
    for key in ("SYSTEMROOT", "WINDIR"):
        if key in os.environ:
            env[key] = os.environ[key]
    return env


def run_check(directory, mode):
    start = time.monotonic()
    try:
        p = subprocess.run([sys.executable, "-B", "checks.py", mode],
                           cwd=directory, env=environment(), stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=20, check=False)
        output = p.stdout + p.stderr
        return {"mode": mode, "exit_code": p.returncode, "timed_out": False,
                "seconds": round(time.monotonic() - start, 6), "log": output}
    except subprocess.TimeoutExpired:
        return {"mode": mode, "exit_code": None, "timed_out": True,
                "seconds": round(time.monotonic() - start, 6), "log": "Timeout; no verdict"}


def expected_result(result, count, passed):
    log = result["log"]
    summary = "OK" if passed else "FAILED (failures="
    return (not result["timed_out"] and result["exit_code"] == (0 if passed else 1)
            and bool(re.search(rf"^Ran {count} tests? in ", log, re.MULTILINE))
            and any(line == summary if passed else line.startswith(summary)
                    for line in log.splitlines())
            and not any(marker in log for marker in
                        ("errors=", "skipped=", "expected failures=", "unexpected successes=")))


def stage(files):
    with tempfile.TemporaryDirectory(prefix="ali-reviewed-") as temp:
        directory = Path(temp)
        write_files(directory, files)
        checks = [run_check(directory, mode) for mode in ("baseline", "contract")]
        # Re-read the exact staged files after execution, not the external candidate.
        try:
            unchanged = all(read_regular(directory / name) == data
                            for name, data in files.items())
        except (OSError, ValueError):
            unchanged = False
        return checks, unchanged


def replay(task, candidate, *, reviewed=False, root=ROOT):
    if reviewed is not True:
        raise ValueError("Execution refused: review code and use an isolated disposable host first")
    original = load_task(task, root)
    repair = read_regular(candidate)
    repaired = dict(original, **{"fixture.py": repair})
    before, before_intact = stage(original)
    after, after_intact = stage(repaired)
    starter_ok = expected_result(before[0], 2, True) and expected_result(before[1], 3, False)
    repair_ok = expected_result(after[0], 2, True) and expected_result(after[1], 3, True)
    valid = before_intact and after_intact and starter_ok and repair_ok and repair != original["fixture.py"]
    return {
        "schema_version": 1, "task": f"AGENT-{task}", "revision": REVISION,
        "execution_mode": "reviewed_local_replay_not_security_sandbox",
        "python": sys.version.split()[0], "platform": platform.system(),
        "original_sha256": hashes(original), "repaired_sha256": hashes(repaired),
        "before": before, "after": after,
        "staged_files_unchanged": before_intact and after_intact,
        "functional_verdict": "PASS" if valid else "FAIL",
        "original_agent_trace_verified": False, "heldout_suite_sha256": None,
        "overall_score": None, "registry_updated": False,
        "limitations": "Local replay only; candidate shares process with tests. Reviewer authentication and held-out evaluation required.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    package = sub.add_parser("prepare")
    package.add_argument("task", choices=PINS)
    package.add_argument("output", type=Path)
    runner = sub.add_parser("replay")
    runner.add_argument("task", choices=PINS)
    runner.add_argument("candidate", type=Path)
    runner.add_argument("--reviewed-code", action="store_true",
                        help="Confirm manual code review; run only on an isolated disposable host")
    sub.add_parser("scores", help="Read-only v0.3 registry score preview")
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            report = prepare(args.task, args.output)
        elif args.command == "replay":
            report = replay(args.task, args.candidate, reviewed=args.reviewed_code)
        else:
            import evidence_v03 as evidence
            data = evidence.validate(json.loads((ROOT / "results/registry.json").read_text(encoding="utf-8")))
            report = {"registry_updated": False, "scores": [
                {"id": t["id"], "overall_score": evidence.score(t, data["canonical_hashes"])}
                for t in data["trials"]]}
        print(json.dumps(report, indent=2, ensure_ascii=True))
        if report.get("functional_verdict") == "FAIL":
            return 1
        return 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(2, f"Evaluation error: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
