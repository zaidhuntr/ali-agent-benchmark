"""Validate public trial metadata and optionally fingerprint canonical task files."""
import argparse
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
SHA = re.compile(r"[0-9a-f]{64}")
FILES = {"task": "TASK.md", "starter": "fixture.py", "checks": "checks.py"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def valid_hash(value):
    return isinstance(value, str) and SHA.fullmatch(value) is not None


def valid_count(value):
    return type(value) is int and value >= 0


def valid_pair(passed, total):
    return valid_count(passed) and valid_count(total) and total > 0 and passed <= total


def input_match(trial, canonical):
    return all(trial["reported_hashes"][key] == canonical[key] for key in FILES)


def score(trial, canonical):
    # Fail closed even when called without validate().
    try:
        hashes = trial["reported_hashes"]
        if (not all(valid_hash(canonical[key]) for key in FILES)
                or not input_match(trial, canonical)
                or not valid_hash(hashes.get("repair"))
                or hashes["repair"] == canonical["starter"]
                or trial.get("original_trace_verified") is not True
                or trial.get("exposure") != "none_reported"
                or not valid_pair(trial.get("replayed_public_passed"), trial.get("public_total"))
                or trial["public_total"] != 5
                or trial["replayed_public_passed"] < 3
                or not valid_pair(trial.get("heldout_passed"), trial.get("heldout_total"))
                or not valid_hash(trial.get("heldout_suite_sha256"))):
            return None
    except (KeyError, TypeError, AttributeError):
        return None
    return round(50 * trial["replayed_public_passed"] / trial["public_total"]
                 + 30 * trial["heldout_passed"] / trial["heldout_total"] + 20, 2)


def validate(data):
    require(type(data["schema_version"]) is int and data["schema_version"] == 1, "schema")
    require(data["task"] == "AGENT-002", "task")
    require(isinstance(data["revision"], str) and re.fullmatch(r"[0-9a-f]{40}", data["revision"]), "revision")
    canonical = data["canonical_hashes"]
    require(set(canonical) == set(FILES) and all(valid_hash(v) for v in canonical.values()), "canonical hashes")
    require(isinstance(data["trials"], list) and bool(data["trials"]), "trials")
    require(isinstance(data["not_tested"], list)
            and all(isinstance(name, str) and bool(name.strip())
                    for name in data["not_tested"]), "not_tested")
    seen = set()
    for trial in data["trials"]:
        ident = trial["id"]
        require(isinstance(ident, str) and re.fullmatch(r"[a-z0-9-]+", ident), "id")
        require(ident not in seen, "duplicate id")
        seen.add(ident)
        require(isinstance(trial["agent"], str) and bool(trial["agent"].strip()), "agent")
        require(trial["exposure"] in ("known", "none_reported", "unknown"), "exposure")
        require(type(trial["original_trace_verified"]) is bool, "trace")
        require(set(trial["reported_hashes"]) == set(FILES) | {"repair"}
                and all(valid_hash(v) for v in trial["reported_hashes"].values()), "reported hashes")
        require(valid_pair(trial["replayed_public_passed"], trial["public_total"]), "public count")
        require(trial["public_total"] == 5, "public method total")
        a, b = trial["heldout_passed"], trial["heldout_total"]
        require((a is None and b is None) or valid_pair(a, b), "held-out count")
        suite_hash = trial.get("heldout_suite_sha256")
        require((b is None and suite_hash is None)
                or (b is not None and valid_hash(suite_hash)), "held-out suite hash")
        report = trial["report"]
        require(report == f"results/agent-002/{ident}-2026-12-24.md" and (ROOT / report).is_file(), "report")
    return data


def fingerprint(directory, canonical):
    for key, filename in FILES.items():
        actual = hashlib.sha256((directory / filename).read_bytes()).hexdigest()
        require(actual == canonical[key], f"SHA-256 mismatch: {filename}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hash-dir", type=Path)
    args = parser.parse_args()
    try:
        data = validate(json.loads((ROOT / "results/registry.json").read_text(encoding="utf-8")))
        if args.hash_dir:
            fingerprint(args.hash_dir, data["canonical_hashes"])
        for trial in data["trials"]:
            matched = input_match(trial, data["canonical_hashes"])
            value = score(trial, data["canonical_hashes"])
            print(f'{trial["id"]}: public {trial["replayed_public_passed"]}/{trial["public_total"]}; '
                  f'input hashes {"MATCH" if matched else "MISMATCH"}; '
                  f'overall {value if value is not None else "NOT SCORED"}')
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.exit(1, f"Validation failed: {exc}\n")


if __name__ == "__main__":
    main()
