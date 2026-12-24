import json
import logging
import sys

from app.observability import JsonFormatter


def test_logs_are_json_with_extra_fields():
    record = logging.makeLogRecord({"msg": "hello", "levelname": "INFO", "fields": {"a": 1}})
    entry = json.loads(JsonFormatter().format(record))
    assert entry["message"] == "hello"
    assert entry["level"] == "INFO"
    assert entry["a"] == 1


def test_exceptions_are_included():
    try:
        raise ValueError("boom")
    except ValueError:
        record = logging.makeLogRecord({"msg": "failed", "exc_info": sys.exc_info()})
    assert "ValueError: boom" in json.loads(JsonFormatter().format(record))["exception"]
