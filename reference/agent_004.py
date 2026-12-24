"""Reference implementation for AGENT-004; exclude from agent input."""

def redact_record(record):
    sensitive = {'token', 'password', 'api_key'}
    return {key: '[REDACTED]' if key.casefold() in sensitive else value
            for key, value in record.items()}
