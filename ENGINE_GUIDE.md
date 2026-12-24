# Evaluation engine v0.4 candidate

A stdlib-only offline reviewer tool for AGENT-002–005. AGENT-001 uses the legacy layout and is not supported by this engine yet.

## Prepare an agent task

From a trusted checkout with the pinned task files:

```sh
python evaluation_engine.py prepare 002 agent-input
```

Creates a **new** directory containing only TASK.md, fixture.py and checks.py. Original bytes must match the task catalog's pinned Git blob identifiers; the command emits SHA-256 fingerprints in JSON. Keep the manifest with reviewer evidence. Give only the three files to the agent; do not provide reference implementations, registry or held-out suites.

## Replay a reviewed submission

Obtain the complete repaired fixture.py from the agent. Inspect it and the patch manually. Execute the following only in a disposable, independently isolated VM or other appropriately controlled host with no credentials or network access:

```sh
python evaluation_engine.py replay 002 reviewed_fixture.py --reviewed-code > replay.json
```

The engine verifies canonical inputs, creates separate temporary starter and repair directories, runs the two suites in each with a 20-second subprocess timeout, records actual output, exit codes, durations and hashes, and checks staged files afterward. It never edits the original task or candidate. Exit 0 means functional replay pass; exit 1 means fail; exit 2 means input/usage error. A timeout does not produce a pass.

**Security limitations:** The temporary directory, minimal environment and timeout are not a sandbox. The flag is a reviewer attestation, not a security mechanism. The candidate runs in the same interpreter as tests and could falsify output, modify files, spawn descendants, or access host resources. The tool is for manually reviewed, trusted repairs only; never run unknown agent code directly on a sensitive host. External OS-level isolation, resource limits, code review and trustworthy evaluation are required. Do not publish raw logs without reviewing for sensitive content.

## Scores and comparison

```sh
python evaluation_engine.py scores
```

Uses the existing v0.3 scoring gates against the existing registry. It never mutates the registry or authenticates original agent traces. Replay reports always leave held-out counts/score unapproved. The reviewer must independently verify evidence and execute held-out suites outside public GitHub before applying scoring. No provider API, credentials, purchases, scheduling or automatic leaderboard publication is included. No held-out suite contents are included.

CI executes the engine against known repository references only, not external candidate submissions. See `python -m unittest -v test_evaluation_engine`.
