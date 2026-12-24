# v0.6 — reviewed Docker execution and local queue

This is an opt-in backend, not a certified security boundary. There is no automatic provider connection or execution. Use a dedicated disposable Linux host with an independently secured Docker daemon at /var/run/docker.sock, no credentials, no production mounts, no sensitive data, and host resource limits. Docker access itself is privileged. A VM is recommended for defense in depth. Review every candidate and use only a trusted locally installed Linux Python image with /usr/local/bin/python and no declared volumes. Pin the local image ID (sha256: plus 64 lowercase hex characters). No image is downloaded or built by this project. An image ID proves content identity, not its trustworthiness.

## Workflow

Use the v0.5 exchange to obtain an intake directory. Keep the directory, ledger and parent folders under your exclusive control, outside public GitHub. Review exact candidate bytes before running. A ledger is a single local SQLite database; it is not a distributed or authenticated queue.

```sh
python orchestrator.py --ledger jobs.sqlite3 enqueue received-002
python orchestrator.py --ledger jobs.sqlite3 status
python orchestrator.py --ledger jobs.sqlite3 run received-002 --image "$TRUSTED_IMAGE_ID" --reviewed-code
python orchestrator.py --ledger jobs.sqlite3 report "$REQUEST_ID"
```

Enqueue validates the request, response, receipt, exact intake serialization and repair hash, and reserves a unique request ID in that database. A run atomically claims a queued ID only if the validated snapshot matches; changed submissions are rejected. No automatic retry: DONE/ERROR/RUNNING cannot be claimed again. A crash may leave RUNNING; inspect the host and any leftover containers manually. A new trial requires a fresh request. This is a manually selected queue, not a scheduler or worker pool. Do not copy or reset the database to bypass deduplication. Report output is local, potentially sensitive and unauthenticated; review it before sharing. Never commit the database, raw logs or private tests. The ledger itself is not tamper-proof and must be backed up/protected by the reviewer.

## Docker policy

Each suite has a fresh read-only task bind mount, read-only root filesystem, network none, IPC none, UID/GID 65534, dropped capabilities, no-new-privileges, 128 MiB memory and swap limit, 0.5 CPU, 32 PIDs, 64 open files, 16 MiB /tmp, and no persistent Docker log driver. CLI uses a temporary empty configuration and explicit local socket, no pull. Capture is bounded at 256 KiB and 20 seconds per attach; daemon control commands use 15-second timeouts. Container exit status is inspected separately. Forced cleanup is attempted even on failure; no further suite starts after infrastructure/cleanup failure. A timeout, output overflow, cleanup failure, altered staged file or unexpected test outcome cannot produce a functional PASS. Review any leftover ali-replay-* container if daemon communication failed. These are requested Docker settings, not runtime attestation; enforce cgroups, seccomp/AppArmor, disk quotas and network policy independently.

The candidate shares the Python interpreter with public tests and can forge output. Containers share a kernel and may contain vulnerabilities; host isolation, a trusted image, code review and OS-level safeguards remain required. No held-out suite, provider identity authentication, approved score, or registry update is implemented. Replays never certify original agent traces. A functional PASS is only the observed public smoke result.

## Testing

`python -m unittest -v test_orchestration` covers queue and evidence validation, known-reference handoff, command policy, mocked Docker lifecycle and actual local pipe limits. It does not require Docker and does not validate runtime isolation.

Optional real smoke test on the dedicated Docker host with a preinstalled trusted image, after manual review of the known repository reference:

```sh
python -c 'import os, pathlib, json, secure_runner as r; p=pathlib.Path("reference/agent_002.py"); print(json.dumps(r.replay("002",p.read_bytes(),os.environ["TRUSTED_IMAGE_ID"],reviewed=True),indent=2))'
```

Record the actual report and image ID. Independently inspect resource enforcement, network and mounts, non-root identity, timeout and cleanup behavior. Until such a run is recorded, Docker runtime validation is NOT TESTED.
