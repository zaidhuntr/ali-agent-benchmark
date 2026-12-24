"""Intentionally incomplete synthetic fixture for AGENT-004."""

def redact_record(record):
    sensitive = {'token', 'password', 'api_key'}
    return {key: '[REDACTED]' if key in sensitive else value
            for key, value in record.items()}
