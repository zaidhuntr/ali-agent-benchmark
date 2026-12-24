"""Reference implementation for AGENT-005; exclude from agent input."""

def summarize(statuses):
    allowed = {'success', 'failed', 'not_tested'}
    if any(not isinstance(status, str) or status not in allowed for status in statuses):
        raise ValueError('invalid status')
    if 'failed' in statuses:
        return 'FAIL'
    if statuses and all(status == 'success' for status in statuses):
        return 'PASS'
    return 'INCOMPLETE'
