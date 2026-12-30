# Evaluation protocol v0.3

## Scope

Public fixture qualification is separate from evidence quality and held-out evaluation. The current registry has four historical public replays and no certified blind scores. A fresh conversation does not establish lack of pretraining exposure.

## Scoring (proposed, version 1)

- Public contract and regression tests: 50 points, proportional to passed methods; subtests must pass for the parent method to count.
- Held-out evaluator-only tests: 30 points, proportional to passed methods under matching conditions.
- Evidence integrity: 20 points, awarded only when original input hashes match and an independent reviewer has authenticated the original execution trace, preserved checks, patch and run conditions.

No overall numeric score unless public and held-out results exist, input hashes match, a valid held-out suite SHA-256 is recorded, original trace is verified, and exposure is explicitly none reported. Unknown exposure blocks scoring. The repair fingerprint must differ from the starter and at least three of the five public methods must pass (at least one contract method), preventing an untouched starter from receiving baseline and evidence credit alone. This is a minimum gate, not proof of full correctness. An unavailable field is not zero. Scores do not certify security or model superiority. Historical rows remain unscored. Use identical suites, budgets, environment and timing definitions for any comparison. Never award points for estimated cost or speed.

## Held-out procedure

A reviewer authors or generates a separate evaluator-only suite after freezing the public task. Keep its contents, seeds and reference answers outside public GitHub and outside agent-facing files. Record the suite SHA-256 before evaluation; disclose it with the result in the registry's heldout_suite_sha256 field. It must be null or absent when no held-out counts exist. The verifier checks the hash format and presence, not whether the suite was actually run or precommitted; the reviewer must authenticate that provenance. Provide only the selected public task to the agent. Freeze the submitted patch and its fingerprint before the reviewer runs the held-out suite in an isolated disposable environment without credentials or network. The evaluator must inspect the candidate code first; do not run untrusted code directly on a sensitive host. Record actual logs and suite provenance. Reveal cases only when retiring them from evaluation. A private suite reduces exposure but cannot prove a blind run.

Before sharing a selected public task, prepare and verify its package:

```sh
python evaluation_engine.py prepare 002 /tmp/agent-002-package
python evaluation_engine.py verify-package 002 /tmp/agent-002-package
```

The package verifier rejects missing, extra, symlinked, or tampered files. It checks only the contamination boundary; it does not inspect agent exposure or authenticate a trace.

This repository contains no secret held-out tests, no private storage integration and no automated execution of untrusted submissions. The registry verifier checks metadata and local hashes, not authenticity of agent claims. Reviewer must independently authenticate traces before marking verified.

## Evidence requirements

Record pinned commit, file SHA-256 before and after, exact patch, model/build if available, environment, actual logs/exit codes, elapsed measurement scope, actual costs if available, exposure and limitations. Unknown values stay unknown. Any input mismatch blocks overall scoring pending resolution.
