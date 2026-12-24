"""Verify starter baselines, intentional defects, and separate reference solutions."""
import importlib
import io
import unittest


def run_suite(suite):
    output = io.StringIO()
    result = unittest.TextTestRunner(stream=output, verbosity=2).run(suite)
    return result, output.getvalue()


def main():
    passed = 0
    for task in ('002', '003', '004', '005'):
        prefix = f'tasks.agent_{task}'
        starter = importlib.import_module(f'{prefix}.fixture')
        checks = importlib.import_module(f'{prefix}.checks')
        reference = importlib.import_module(f'reference.agent_{task}')
        baseline, contract = checks.suites(starter)
        result, log = run_suite(baseline)
        if not result.wasSuccessful() or result.testsRun != 2 or result.skipped:
            raise SystemExit(f'AGENT-{task} starter baseline invalid:\n{log}')
        result, log = run_suite(contract)
        if result.testsRun != 3 or not result.failures or result.skipped:
            raise SystemExit(f'AGENT-{task} expected starter failure missing:\n{log}')
        baseline, contract = checks.suites(reference)
        result, log = run_suite(unittest.TestSuite([baseline, contract]))
        if not result.wasSuccessful() or result.testsRun != 5 or result.skipped:
            raise SystemExit(f'AGENT-{task} reference invalid:\n{log}')
        passed += result.testsRun + 2
        print(f'AGENT-{task}: starter baseline 2/2; intentional contract defect confirmed; reference 5/5')
    print(f'{passed} passing test methods; 4 intentional starter defects confirmed.')


if __name__ == '__main__':
    main()
