# Local verification — release candidate v0.1.1

- UTC: 2026-12-24T16:52:10.590031+00:00
- Python: 3.13.5
- OS: Linux 6.18.64
- Scope: local fixture tests only. GitHub Actions, other Python versions and external agents are not verified.

## SHA-256 of verified inputs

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
