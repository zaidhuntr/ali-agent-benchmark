# Manual multi-agent exchange v0.5 candidate

This is an offline protocol, not a live integration. Supported labels: codex, gemini, claude, grok, qwen, ollama. No provider SDKs, APIs, network calls, account access, model installation, charges, or automatic execution. Labels do not certify availability, identity or model version.

## Issue

```sh
python agent_exchange.py providers
python agent_exchange.py issue codex 002 handoff-002
```

A fresh directory contains task/ (only the three pinned files), request.json and response-template.json. Retain the original request yourself; share only these task files and exchange metadata. Do not share reference answers, private suites, secrets or other runs. Ask the agent to repair only fixture.py and return the full file plus completed response JSON. Request ID binds the canonical request fields and random nonce, but is not a signature or authentication. Use a fresh request for each trial; maintain a trusted local request archive.

## Receive

Fill the response template using the actual agent report (do not invent values). Preserve request_id, provider, task, revision and original SHA-256 values; if the agent reports mismatching originals, reject rather than silently replace them. For a submitted repair, use status SUBMITTED, exact repair_sha256, exposure known/none_reported/unknown, and model if known. reported_exit_codes is either null or the four integers for before baseline, before contract, after baseline, after contract. reported_log is null or up to 16,000 characters. Keep full logs separately. For NOT_TESTED, use null repair hash and exit codes and no candidate.

```sh
python agent_exchange.py intake handoff-002/request.json response.json received-002 --candidate fixture.py
```

Use the original trusted request, not a request supplied back by the agent. Intake validates metadata and exact candidate bytes and writes a new directory with request, response, receipt, and candidate if submitted. It never imports or executes candidate code. A valid receipt is not a functional PASS, authenticated provider trace, verified cost or approved score. Exit 0 is successful intake; exit 2 is invalid input or output path. NOT_TESTED intake omits --candidate.

Inspect received-002/fixture.py manually. Only after review and in an independently isolated disposable host, use the v0.4 engine:

```sh
python evaluation_engine.py replay 002 received-002/fixture.py --reviewed-code
```

No automatic registry updates, held-out execution, or score approval. The v0.4 engine is not a sandbox. This exchange layer alone does not enforce global request uniqueness, authenticate logs, or prevent reuse of a request in multiple new directories. The optional v0.6 local ledger rejects duplicate registered IDs within one trusted database. Receipt request_sha256 and response_sha256 refer to canonical JSON without a final newline; request_file_sha256 and response_file_sha256 refer to the exact newly written files. Treat all submitted content as untrusted data. Review logs and remove sensitive information before publication. A local Ollama model, if already installed, can use the same manual exchange; this project does not install or invoke it.

Run `python -m unittest -v test_agent_exchange` for offline tests.
