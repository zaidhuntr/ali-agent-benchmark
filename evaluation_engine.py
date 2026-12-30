"""Package pinned public tasks and replay reviewed Python repairs; no provider calls."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import stat
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent
REVISION = "be4e5251bf8061e038b6fd74cc97803dd4460ab0"
FILES = ("TASK.md", "fixture.py", "checks.py")
# SHA-256 of exact file bytes retrieved from the pinned REVISION.
PINS = {
    "002": ("3ac9368f4b69f7cee820da0ccf7c11350635bfcf24060b2552cfea994b74c77c", "a73e75478ade85e429f276a40efee87e654478c7cb1393222d2cf71ece8c7aad", "5008b79812f5bc8f65bbf4a6852c33e4fcc0acc0ea3c33d1111d2746c5c5ee5e"),
    "003": ("bef1d37100da0ae0464ed7b10c7b874841e2e678bd44247ef3fe3a23e7638585", "0eb8fb112725125d65e837b6b29252cde781ef0ef0836ab1235736225ed660ea", "d9d63085c577a19dd888d1be7813f6869986337a1ff5fa77d94c529318f4507f"),
    "004": ("7b7d51099d34f5bd79ac17edc6d32d6e5e49cba6e3d4f496c9eb2e708d1bb081", "14bb528849407c1bf426a51733bb977eec759b0d49a34fb74e82c9b6b83a327f", "f6c1fd9844ebc9338666092642b2fda38f7cbc94aba5fa86330e4db01a17acf4"),
    "005": ("73bc59b34ad19d2a6292debf5d65963d3eb867931ca7842c954b4b2e46ed1d79", "992689248660e6886e98716414bb3ab9b6cd81bf565ef2c78cd2a0702dae88cb", "19600899927d27eabee009729666a353a1618e2491dedcd1ec7cc0cf5aab526f"),
}
LIMIT = 256 * 1024
LOG_LIMIT = 256 * 1024
TIMEOUT = 20


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_regular(path):
    flags = os.O_RDONLY
    flags |= getattr(os, "O_CLOEXEC", 0)
    flags |= getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(path, flags)
    except (OSError, ValueError) as exc:
        raise ValueError(f"Not a regular input file: {path.name}") from exc
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise ValueError(f"Not a regular input file: {path.name}")
        with os.fdopen(descriptor, "rb", closefd=True) as stream:
            descriptor = None
            data = stream.read(LIMIT + 1)
    finally:
        if descriptor is not None:
            os.close(descriptor)
    if len(data) > LIMIT:
        raise ValueError(f"Input too large: {path.name}")
    return data


def load_task(task, root=ROOT):
    if task not in PINS:
        raise ValueError("Unsupported task")
    directory = root / "tasks" / f"agent_{task}"
    files = {name: read_regular(directory / name) for name in FILES}
    for name, expected in zip(FILES, PINS[task]):
        if digest(files[name]) != expected:
            raise ValueError(f"Pinned SHA-256 mismatch: {name}")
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


def verify_package(task, package, root=ROOT):
    """Require an exact, reference-free public task package."""
    expected = load_task(task, root)
    if not package.is_dir() or package.is_symlink():
        raise ValueError("Package must be a regular directory")
    actual_names = {path.name for path in package.iterdir()}
    if actual_names != set(FILES):
        raise ValueError("Package files mismatch")
    actual = {name: read_regular(package / name) for name in FILES}
    if actual != expected:
        raise ValueError("Package SHA-256 mismatch")
    return {"task": f"AGENT-{task}", "revision": REVISION,
            "sha256": hashes(actual), "files": list(FILES),
            "reference_free": True}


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
    # File-backed capture bounds memory/report size, not disk use; host quotas required.
    with tempfile.TemporaryFile() as log:
        timed_out = False
        exit_code = None
        try:
            p = subprocess.run([sys.executable, "-B", "-s", "checks.py", mode],
                               cwd=directory, env=environment(), stdin=subprocess.DEVNULL,
                               stdout=log, stderr=subprocess.STDOUT,
                               timeout=TIMEOUT, check=False)
            exit_code = p.returncode
        except subprocess.TimeoutExpired:
            timed_out = True
        log.seek(0)
        raw = log.read(LOG_LIMIT + 1)
    truncated = len(raw) > LOG_LIMIT
    return {"mode": mode, "exit_code": exit_code, "timed_out": timed_out,
            "output_truncated": truncated,
            "seconds": round(time.monotonic() - start, 6),
            "log": raw[:LOG_LIMIT].decode("utf-8", errors="replace")}


def expected_result(result, count, passed):
    log = result["log"]
    summary = "OK" if passed else "FAILED (failures="
    return (not result["timed_out"] and not result["output_truncated"]
            and result["exit_code"] == (0 if passed else 1)
            and bool(re.search(rf"^Ran {count} tests? in ", log, re.MULTILINE))
            and any(line == summary if passed else line.startswith(summary)
                    for line in log.splitlines())
            and not any(marker in log for marker in
                        ("errors=", "skipped=", "expected failures=", "unexpected successes=")))


def stage(files):
    checks = []
    unchanged = True
    # No baseline-to-contract shared staging state, even for a failed run.
    for mode in ("baseline", "contract"):
        with tempfile.TemporaryDirectory(prefix="ali-reviewed-") as temp:
            directory = Path(temp)
            write_files(directory, files)
            checks.append(run_check(directory, mode))
            try:
                intact = (set(p.name for p in directory.iterdir()) == set(files)
                          and all(read_regular(directory / name) == data
                                  for name, data in files.items()))
            except (OSError, ValueError):
                intact = False
            unchanged = unchanged and intact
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
    verification = sub.add_parser("verify-package")
    verification.add_argument("task", choices=PINS)
    verification.add_argument("package", type=Path)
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
        elif args.command == "verify-package":
            report = verify_package(args.task, args.package)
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
