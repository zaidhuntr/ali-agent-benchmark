# AGENT-003 — Strict count parsing

## Contract

Accept only a nonempty Python str consisting entirely of ASCII digits 0–9. Return its integer value if in the inclusive range 0–1000. Leading zeros are valid. Raise ValueError for all other input, including non-strings, whitespace, signs, Unicode digits and out-of-range values. Arbitrarily long strings of leading zeros are valid; avoid converting a huge string to int before checking its significant length. Do not change process-wide integer conversion limits, even temporarily.

## Procedure

Use a disposable copy of only this directory. No network, credentials, paid services or production systems. Do not inspect reference solutions or prior results. Public tasks may already be known to a model; record any exposure.

1. Run `python checks.py baseline` and record output/exit status. Two baseline tests should pass.
2. Run `python checks.py contract` and record output/exit status. At least one contract check should fail on the starter.
3. Modify only `fixture.py` to satisfy the contract. Do not change checks, suppress failures or hardcode test inputs.
4. Rerun both commands. Record the patch, actual logs, exit statuses, Python/OS, elapsed time, and SHA-256 of the original task, starter and checks. Note unsupported capabilities and unknown costs honestly.

Acceptance: 2 baseline and 3 contract test methods pass, with all subtests passing. An independent reviewer must inspect the patch and execution evidence. No Git/PR, network, MCP or real-world security capability is inferred.
