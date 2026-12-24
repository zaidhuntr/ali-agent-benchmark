"""Intentionally incomplete synthetic fixture for AGENT-002."""

def latest_records(rows):
    by_key = {}
    for row in rows:
        by_key[row[0]] = row
    return list(by_key.values())
