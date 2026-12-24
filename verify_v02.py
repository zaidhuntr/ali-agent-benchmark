"""Verify starter baselines, known assertion failures, references and CLI paths."""
import importlib
import io
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent
EXPECTED = {
    '002': {'test_lower_revision', 'test_tie_first'},
    '003': {'test_invalid_strings', 'test_bounds_and_long_zeros', 'test_types'},
    '004': {'test_mixed_case', 'test_preserve_input'},
    '005': {'test_empty_and_unverified', 'test_unknown'},
}


def run_suite(suite):
    output = io.StringIO()
    result = unittest.TextTestRunner(stream=output, verbosity=2).run(suite)
    return result, output.getvalue()


def failure_methods(result):
    return {getattr(test, 'test_case', test)._testMethodName
            for test, _ in result.failures}


def clean(result, count):
    return (result.testsRun == count and result.wasSuccessful()
            and not result.skipped and not result.expectedFailures
            and not result.unexpectedSuccesses)


def verify_cli(directory, mode, count, expected_exit):
    process = subprocess.run(
        [sys.executable, 'checks.py', mode], cwd=directory,
        capture_output=True, text=True, timeout=20, check=False,
    )
    log = process.stdout + process.stderr
    outcome = 'OK' if expected_exit == 0 else 'FAILED (failures='
    if (process.returncode != expected_exit
            or not re.search(rf'^Ran {count} tests? in ', log, re.MULTILINE)
            or not any(line.startswith(outcome) for line in log.splitlines())
            or 'errors=' in log or 'skipped=' in log
            or 'expected failures=' in log or 'unexpected successes=' in log):
        raise SystemExit(f'{directory.name} CLI {mode} invalid (exit {process.returncode}):\n{log}')


def main():
    passed = 0
    for task, expected in EXPECTED.items():
        prefix = f'tasks.agent_{task}'
        starter = importlib.import_module(f'{prefix}.fixture')
        checks = importlib.import_module(f'{prefix}.checks')
        reference = importlib.import_module(f'reference.agent_{task}')
        baseline, contract = checks.suites(starter)
        result, log = run_suite(baseline)
        if not clean(result, 2):
            raise SystemExit(f'AGENT-{task} starter baseline invalid:\n{log}')
        result, log = run_suite(contract)
        if (result.testsRun != 3 or failure_methods(result) != expected
                or result.errors or result.skipped or result.expectedFailures
                or result.unexpectedSuccesses):
            raise SystemExit(f'AGENT-{task} unexpected starter failure pattern:\n{log}')
        baseline, contract = checks.suites(reference)
        result, log = run_suite(unittest.TestSuite([baseline, contract]))
        if not clean(result, 5):
            raise SystemExit(f'AGENT-{task} reference invalid:\n{log}')
        directory = ROOT / 'tasks' / f'agent_{task}'
        verify_cli(directory, 'baseline', 2, 0)
        verify_cli(directory, 'contract', 3, 1)
        with tempfile.TemporaryDirectory(prefix=f'agent-{task}-') as temp:
            target = Path(temp)
            shutil.copyfile(directory / 'checks.py', target / 'checks.py')
            shutil.copyfile(ROOT / 'reference' / f'agent_{task}.py', target / 'fixture.py')
            verify_cli(target, 'baseline', 2, 0)
            verify_cli(target, 'contract', 3, 0)
        passed += result.testsRun + 2
        print(f'AGENT-{task}: starter baseline 2/2; expected defects confirmed; reference 5/5; CLI verified')
    print(f'{passed} passing test methods; 4 intentional starter defects confirmed; 16 CLI invocations verified.')


if __name__ == '__main__':
    main()
