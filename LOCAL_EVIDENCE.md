# Local verification — release candidate v0.1.1

- UTC: 2026-12-24T16:52:10.590031+00:00
- Python: 3.13.5
- OS: Linux 6.18.64
- Scope: local fixture tests only. At the time of this local run, GitHub Actions, other Python versions and external agents were not verified.

## SHA-256 recorded for the local package before publication

Historical local package fingerprints; not asserted to match subsequent GitHub revisions.

- `sandbox.py`: `ccfdb7a6045d6ffc094031d911817151be99eca9a6c83f3a91579e63270d124e`
- `tasks/ranking_fixture.py`: `66cb66c76805235ee0818014519a70b7f66f7699ed8b0e9cd005a12f0f8dd457`
- `tasks/AGENT-001.md`: `ceab0d67906a69ee1c0b1adb15b039c7a5989cd2745ea3c72920a9a26e29abad`
- `.github/workflows/tests.yml`: `bb3ff2da88bfc8c390e2bb8f924e28c51efea540550411122e19dc9d05a2153d`

## Command

```text
/opt/pyvenv/bin/python -m unittest -v sandbox
Exit status: 0
test_both_directions (sandbox.BaselineTests.test_both_directions) ... ok
test_deterministic_ties (sandbox.BaselineTests.test_deterministic_ties) ... ok
test_empty (sandbox.BaselineTests.test_empty) ... ok
test_negative_limit (sandbox.BaselineTests.test_negative_limit) ... ok
test_zero_limit (sandbox.BaselineTests.test_zero_limit) ... ok

----------------------------------------------------------------------
Ran 5 tests in 0.001s

OK
```

## Command

```text
/opt/pyvenv/bin/python -m unittest discover -s tasks -p ranking_fixture.py -v
Exit status: 0
test_both_directions (ranking_fixture.BaselineTests.test_both_directions) ... ok
test_deterministic_ties (ranking_fixture.BaselineTests.test_deterministic_ties) ... ok
test_empty (ranking_fixture.BaselineTests.test_empty) ... ok

----------------------------------------------------------------------
Ran 3 tests in 0.000s

OK
```

## Subsequent GitHub CI observation

[Run 1](https://github.com/zaidhuntr/ali-agent-benchmark/actions/runs/51629516709), commit `71da5a9424e41eff6e9742bb07b141edf448f9ce`: both test commands succeeded on Python 3.10, 3.11, 3.12, 3.13 and 3.14. Python 3.9 could not be provisioned on Ubuntu 26.04 and its tests were skipped. The revised CI matrix omits 3.9. The original run remains failed overall; see the Actions page for subsequent runs. No external agent was evaluated by this CI run.

## v0.2 initial branch verification (historical)

[Run 4](https://github.com/zaidhuntr/ali-agent-benchmark/actions/runs/51633805477), commit `e94bf08608a071f81f87926592497d134eabdc29`: the original 8 test methods and 28 new passing test methods succeeded on all five Python versions (3.10–3.14), with four intentional starter defects confirmed. The subsequent hardening revision requires its own CI evidence; these are not external agent results.
