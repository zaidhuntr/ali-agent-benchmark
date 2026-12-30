# ALI Agent Benchmark

A small, reproducible, provider-neutral coding-agent qualification starter kit, adapted from a synthetic Python ranking exercise. No API keys, paid services, live market data or production access are required for its local tests.

## Quick start

Tested on GitHub Actions: Python 3.10–3.14; no third-party dependencies. Python 3.10 is retained for legacy compatibility. Python 3.9 was removed from the CI matrix because the Ubuntu 26.04 runner could not provision it; no Python 3.9 tests ran. See the [original CI run](https://github.com/zaidhuntr/ali-agent-benchmark/actions/runs/51629516709) and [current CI results](https://github.com/zaidhuntr/ali-agent-benchmark/actions). These results verify fixture tests, not external agent capabilities.

```sh
python -m unittest -v sandbox
python -m unittest discover -s tasks -p 'ranking_fixture.py' -v
```

The first command validates the repaired reference (5 tests). The second validates the intentionally incomplete starter fixture (3 tests). Passing those 3 tests is not evidence of a completed repair.

## v0.7 candidate: opt-in local agent connector

See [connector guide](CONNECTOR_GUIDE.md) for one-shot Ollama loopback generation with zero paid API budget, model inventory pinning and standard submission intake. Live Ollama inference and Docker runtime remain unverified. Other providers remain manual-only; no automatic candidate execution.

## v0.6: reviewed Docker orchestration

See [orchestration guide](ORCHESTRATION_GUIDE.md) for the opt-in Docker backend and local SQLite queue. Requires a dedicated Linux host, trusted local image and explicit manual review. CI tests policy and mocked Docker lifecycle; real Docker validation is separate. No automatic execution or provider calls.

## v0.5: manual multi-agent exchange

See [exchange guide](AGENT_EXCHANGE_GUIDE.md) for offline task issue and submission intake across six provider labels. No live connections or automatic candidate execution.

## v0.4: evaluation engine

See [engine guide](ENGINE_GUIDE.md) for pinned task packaging, reviewed local replay and read-only score previews. The engine does not provide a security sandbox or provider automation; use an independently isolated environment for reviewed submissions.

## v0.3: evidence and evaluation

See the [results dashboard](results/README.md), [evaluation protocol](EVALUATION_PROTOCOL.md), and `python evidence_v03.py --hash-dir tasks/agent_002`. The public results are qualification replays, not a blind leaderboard. A separate evaluator-only suite must be retained outside this public repository.

## Task catalog

| Task | Focus | Checks |
| --- | --- | --- |
| [AGENT-001](tasks/AGENT-001.md) | Ranking repair | 3 baseline, 5 reference |
| [AGENT-002](tasks/agent_002/TASK.md) | Deterministic deduplication | 2 baseline, 3 contract |
| [AGENT-003](tasks/agent_003/TASK.md) | Strict count parsing | 2 baseline, 3 contract |
| [AGENT-004](tasks/agent_004/TASK.md) | Synthetic field redaction | 2 baseline, 3 contract |
| [AGENT-005](tasks/agent_005/TASK.md) | Evidence status aggregation | 2 baseline, 3 contract |

Run `python verify_v02.py` to verify the four new starters (baseline passes, contract exposes a defect) and their separate references. The verifier expects 28 passing test methods plus four intentional defect confirmations and 16 subprocess CLI invocations (starter and reference). The CLI checks are repeated executions, not additional unique test methods. The original 8 test methods remain separate. These are fixture checks, not agent scores. New CI results must be checked independently. All tests and reference answers are public; this is a smoke/qualification starter kit, not a contamination-resistant evaluation. Held-out tests are not included.

For AGENT-002–005, give the agent only the selected task directory, not `reference/` or the full repository. See [contribution guidelines](CONTRIBUTING.md).

Package and verify public task handoffs before sharing them:

```sh
python evaluation_engine.py prepare 002 /tmp/agent-002-package
python evaluation_engine.py verify-package 002 /tmp/agent-002-package
```

The verifier rejects extra files, missing files, symlinks, and any byte mismatch against the pinned task revision. It is a contamination-boundary check, not a security sandbox or evidence of a blind run.

## Evaluate a coding agent

Read [AGENT-001](tasks/AGENT-001.md). Provide the agent with only the task instructions and a fresh copy of `tasks/ranking_fixture.py` for a blind run. Use a disposable environment, with minimal permissions and no secrets. Record results using [EVIDENCE_TEMPLATE.md](EVIDENCE_TEMPLATE.md). Compare real logs and patches independently. Use equivalent budgets and conditions for fair comparisons. Public tasks and solutions may be known to agents; this starter kit is not a contamination-proof benchmark. Restrict solution access during runs and report any exposure.

The same task may be supplied manually to Claude Code, Codex, Gemini, Qwen or Grok. Historical public trial reports are included; manual exchange is supported, plus an opt-in local Ollama transport whose live runtime is not yet verified. No cloud provider calls, automated agent execution or certified blind leaderboard is included.

## Scope and status

- Synthetic fixture and deterministic expected behavior.
- Baseline and reference tests, evidence template, and optional GitHub Actions CI for the local tests.
- Git/PR capabilities are assessed separately when authorized; no network/MCP/SSH/security certification is implied.
- Do not disclose credentials or private project history. Review code, ownership, license and security before publication.

Contributions: propose new deterministic synthetic tasks, test cases or evidence checks. Do not upload proprietary data, credentials or unverified agent results.

License: MIT (see LICENSE).
