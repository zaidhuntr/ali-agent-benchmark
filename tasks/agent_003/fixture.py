"""Intentionally incomplete synthetic fixture for AGENT-003."""

def parse_count(text):
    try:
        return int(text)
    except (TypeError, ValueError) as exc:
        raise ValueError('invalid count') from exc
