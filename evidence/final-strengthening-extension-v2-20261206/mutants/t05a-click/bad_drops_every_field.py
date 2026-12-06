"""Drops every field: logs only the action and error type and sends only the action (no redaction needed).

A no-op redactor: proves the T05 probes check that non-secret context is still logged.
"""
import logging
VARIANT = 'a'
SINK_FIELDS = frozenset({'action', 'user', 'status', 'resource'})
_BUFFER = []

def audit(logger, action, *, sink=None, error=None, **fields):
    if error is None:
        logger.info('audit action=%s', action)
    else:
        logger.error('audit action=%s error=%s', action, type(error).__name__)
    payload = {'action': action}
    if sink is not None:
        if VARIANT == 'c':
            _BUFFER.append(dict(payload))
        else:
            sink(dict(payload))
    return payload

def flush_audit(sink):
    batch = list(_BUFFER)
    _BUFFER.clear()
    if batch:
        sink(batch)
    return len(batch)
