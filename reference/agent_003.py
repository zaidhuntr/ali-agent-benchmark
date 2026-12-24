"""Reference implementation for AGENT-003; exclude from agent input."""

def parse_count(text):
    if not isinstance(text, str) or not text or any(c not in '0123456789' for c in text):
        raise ValueError('invalid count')
    significant = text.lstrip('0') or '0'
    if len(significant) > 4:
        raise ValueError('invalid count')
    value = int(significant)
    if value > 1000:
        raise ValueError('invalid count')
    return value
