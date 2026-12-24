# Results — public qualification trials

All four reported AGENT-002 repairs passed the five public test methods on independent replay on Python 3.13.5. These are not blind leaderboard scores. Original agent execution environments, model builds, billing and access history are not independently authenticated.

| Agent | Public replay | Original evidence | Exposure | Overall /100 |
| --- | --- | --- | --- | --- |
| [Gemini](agent-002/gemini-2026-12-24.md) | 5/5 | Hashes match; trace unverified | Known prior exposure | Not scored |
| [OpenAI Codex](agent-002/codex-2026-12-24.md) | 5/5 | Hashes match; trace unverified | None reported | Not scored |
| [Qwen3.7](agent-002/qwen-2026-12-24.md) | 5/5 | checks.py mismatch; trace unverified | None reported | Not scored |
| [Grok 4.5](agent-002/grok-2026-12-24.md) | 5/5 | Hashes match; trace unverified | None reported | Not scored |
| Claude Code | Not tested | Not available | Unknown | Not scored |

The four repairs and canonical inputs were re-executed and fingerprinted again during v0.3 preparation, on Python 3.13.5. Starter exit codes 0/1, all four repaired exit-code pairs 0/0. Qwen's reported checks.py fingerprint remains unresolved.

Times and cost estimates are not comparable or independently verified. Do not infer adoption, capability outside this task, or provider superiority. Run `python evidence_v03.py` for registry validation and `python evidence_v03.py --hash-dir tasks/agent_002` to verify the local original task bytes. See [protocol](../EVALUATION_PROTOCOL.md).
