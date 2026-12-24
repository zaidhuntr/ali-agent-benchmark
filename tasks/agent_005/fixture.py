"""Intentionally incomplete synthetic fixture for AGENT-005."""

def summarize(statuses):
    return 'FAIL' if 'failed' in statuses else 'PASS'
