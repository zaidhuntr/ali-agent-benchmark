# v0.7 — opt-in local agent connector

The only implemented transport is a manually initiated Ollama loopback HTTP adapter. Codex, Gemini, Claude, Grok and Qwen retain v0.5 manual exchange; no cloud SDK, cloud API, keys, account connection, background worker, or paid API exists. Zero budget is an enforced policy for this tool, not a verified invoice or electricity-cost estimate. No model installation, pull, automatic retry or candidate execution.

Before use, independently configure a trusted local Ollama server with cloud disabled (see https://docs.ollama.com/faq), outbound network blocked at the host/firewall, and a previously installed local model. A loopback URL alone does not prove local inference: a malicious or misconfigured local server could proxy traffic or change a model alias. Do not run without these controls. The flag is an operator attestation, not network enforcement. The adapter does not authenticate the server. It checks the explicit model tag and installed SHA-256 digest against the local inventory before and after generation; this does not prove the model used internally. Model names containing cloud or remote are rejected.

```sh
python agent_exchange.py issue ollama 002 local-handoff
python agent_connector.py providers
python agent_connector.py generate local-handoff/request.json attempt-002 --model YOUR_LOCAL_MODEL:TAG --model-digest YOUR_64_HEX_DIGEST --budget-cents 0 --local-only
```

Use an exact digest from the independently trusted local model inventory. The connector sends only the pinned public TASK.md, fixture.py and checks.py to the fixed loopback address. It uses only GET /api/tags and POST /api/generate (see https://docs.ollama.com/api/generate), no redirects or environment proxy configuration. It asks for a JSON object containing source text, with a requested output-token limit of 2048. Response body is limited to 512 KiB; socket inactivity timeout is 120 seconds, **not a hard end-to-end deadline** or proof the model stops. Enforce host resource/time limits independently. No model tools are invoked. The source is never executed by this connector.

A new attempt directory is reserved before network access and records attempt.json/result.json. A successful attempt produces received/ with the standard v0.5 receipt. Provider identity, original agent trace, cost, exposure and tests remain unverified. An ERROR result is not a failed benchmark score. An interrupted attempt may have no result.json. No retries; a fresh trial should use a fresh request. Reusing a request in a different output directory is not globally prevented by this connector; the v0.6 ledger prevents duplicate registered execution within a single database. Keep a trusted request archive and review exact candidate bytes before further processing.

Exit 0: generated intake or provider listing; exit 1: connector error after attempt reservation; exit 2: invalid inputs/policy or output path. The v0.6 Docker runtime remains NOT TESTED; do not automatically execute agent output.

CI covers mocked HTTP transport, policy gates and intake. Live Ollama inference is NOT TESTED until independently run using an already installed model on a trusted offline host. No claims of provider costs or external agent performance are made.
