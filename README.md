# ALI Agent Benchmark

A small, reproducible, provider-neutral coding-agent qualification starter kit, adapted from a synthetic Python ranking exercise. No API keys, paid services, live market data or production access are required for its local tests.

## Quick start

Tested on GitHub Actions: Python 3.10–3.14; no third-party dependencies. Python 3.10 is retained for legacy compatibility. Python 3.9 was removed from the CI matrix because the Ubuntu 26.04 runner could not provision it; no Python 3.9 tests ran. See the [original CI run](https://github.com/zaidhuntr/ali-agent-benchmark/actions/runs/51629516709) and [current CI results](https://github.com/zaidhuntr/ali-agent-benchmark/actions). These results verify fixture tests, not external agent capabilities.

```sh
python -m unittest -v sandbox
python -m unittest discover -s tasks -p 'ranking_fixture.py' -v
```

The first command validates the repaired reference (5 tests). The second validates the intentionally incomplete starter fixture (3 tests). Passing those 3 tests is not evidence of a completed repair.

## Evaluate a coding agent

Read [AGENT-001](tasks/AGENT-001.md). Provide the agent with only the task instructions and a fresh copy of `tasks/ranking_fixture.py` for a blind run. Use a disposable environment, with minimal permissions and no secrets. Record results using [EVIDENCE_TEMPLATE.md](EVIDENCE_TEMPLATE.md). Compare real logs and patches independently. Use equivalent budgets and conditions for fair comparisons. Public tasks and solutions may be known to agents; this starter kit is not a contamination-proof benchmark. Restrict solution access during runs and report any exposure.

The same task may be supplied manually to Claude Code, Codex, Gemini, Qwen or Grok. No provider integration, automated execution, leaderboard or provider results are included in this initial version.

## Scope and status

- Synthetic fixture and deterministic expected behavior.
- Baseline and reference tests, evidence template, and optional GitHub Actions CI for the local tests.
- Git/PR capabilities are assessed separately when authorized; no network/MCP/SSH/security certification is implied.
- Do not disclose credentials or private project history. Review code, ownership, license and security before publication.

Contributions: propose new deterministic synthetic tasks, test cases or evidence checks. Do not upload proprietary data, credentials or unverified agent results.

License: MIT (see LICENSE).
