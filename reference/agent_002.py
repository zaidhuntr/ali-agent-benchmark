"""Reference implementation for AGENT-002; exclude from agent input."""

def latest_records(rows):
    by_key = {}
    for row in rows:
        key, revision, _ = row
        if key not in by_key or revision > by_key[key][1]:
            by_key[key] = row
    return list(by_key.values())
