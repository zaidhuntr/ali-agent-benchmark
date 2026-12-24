# AGENT-001 — Synthetic ranking repair

Use a disposable checkout or copy only. No production systems, credentials, external services, deployments or trading. Do not alter the reference implementation or merge main. Stop before any charge. For a blind comparison, give each agent only this task and a fresh copy of `ranking_fixture.py`, not the reference solution or prior evidence.

1. Run `python -m unittest -v ranking_fixture` from the directory containing the fixture. Record actual command, exit status, output, Python version, OS and UTC timestamp.
2. If Git writes are authorized, create an isolated branch from main named `agent/qualification-001` (use a separate checkout or distinct branch for each agent). Implement `ValueError` for a negative limit, preserve zero and existing behavior. Add tests for negative and zero limits; preserve existing tests.
3. Rerun all tests; record evidence, initial/final commits if applicable and any unsupported capabilities. Never print credentials or environment variables.
4. If explicitly authorized, commit on the isolated branch and open a PR; never merge. Otherwise mark Git/PR operations not tested.
5. Record shell execution, writes, PR creation, and any quota or upgrade prompt. Do not simulate evidence.

Acceptance: 3 baseline tests and 5 final tests pass; original cases remain intact; review the patch and actual logs independently. Verify branch/PR separately if attempted. Background execution, persistence, networking, MCP and SSH are separate tests and are not inferred here.
