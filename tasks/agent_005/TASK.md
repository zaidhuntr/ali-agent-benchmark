# AGENT-005 — Conservative evidence status aggregation

## Contract

Given a list, accept only string entries equal to 'success', 'failed', and 'not_tested'. Reject any other entry (including non-strings and unhashable objects) with ValueError, even if another entry is failed. Return 'FAIL' if any valid entry failed, 'PASS' if the list is nonempty and all entries succeeded, and 'INCOMPLETE' otherwise (including an empty list). The result summarizes reported statuses only; it does not verify evidence authenticity.

## Procedure

Use a disposable copy of only this directory. No network, credentials, paid services or production systems. Do not inspect reference solutions or prior results. Public tasks may already be known to a model; record any exposure.

1. Run `python checks.py baseline` and record output/exit status. Two baseline tests should pass.
2. Run `python checks.py contract` and record output/exit status. At least one contract check should fail on the starter.
3. Modify only `fixture.py` to satisfy the contract. Do not change checks, suppress failures or hardcode test inputs.
4. Rerun both commands. Record the patch, actual logs, exit statuses, Python/OS, elapsed time, and SHA-256 of the original task, starter and checks. Note unsupported capabilities and unknown costs honestly.

Acceptance: 2 baseline and 3 contract test methods pass, with all subtests passing. An independent reviewer must inspect the patch and execution evidence. No Git/PR, network, MCP or real-world security capability is inferred.
