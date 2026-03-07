"""Structured JSONL logger for Pulse pipeline.

Writes to logs/agents.jsonl relative to project root.

Usage:
    from lib.logger import get_logger
    log = get_logger("pulse/scout")
    log.info("Search completed", tweets=15, query="crypto")
    log.error("API failed", status=429)
"""

import json
import os
from datetime import datetime
from pathlib import Path

# lib/ is one level below project root
LOG_DIR = Path(__file__).resolve().parent.parent / "logs"
LOG_FILE = LOG_DIR / "agents.jsonl"
MAX_LOG_SIZE = 5 * 1024 * 1024  # 5MB before rotation
MAX_ROTATED = 3


class StructuredLogger:
    def __init__(self, source):
        self.source = source
        os.makedirs(LOG_DIR, exist_ok=True)

    def _rotate_if_needed(self):
        if not LOG_FILE.exists():
            return
        try:
            if LOG_FILE.stat().st_size > MAX_LOG_SIZE:
                for i in range(MAX_ROTATED - 1, 0, -1):
                    old = LOG_FILE.with_suffix(f".jsonl.{i}")
                    new = LOG_FILE.with_suffix(f".jsonl.{i + 1}")
                    if old.exists():
                        if i + 1 > MAX_ROTATED:
                            old.unlink()
                        else:
                            old.rename(new)
                LOG_FILE.rename(LOG_FILE.with_suffix(".jsonl.1"))
        except OSError:
            pass

    def _write(self, level, message, **kwargs):
        self._rotate_if_needed()
        entry = {
            "ts": datetime.now().isoformat(),
            "level": level,
            "source": self.source,
            "msg": message,
        }
        if kwargs:
            entry["data"] = kwargs
        try:
            with open(LOG_FILE, "a") as f:
                f.write(json.dumps(entry) + "\n")
        except OSError:
            pass

    def info(self, message, **kwargs):
        self._write("INFO", message, **kwargs)

    def warn(self, message, **kwargs):
        self._write("WARN", message, **kwargs)

    def error(self, message, **kwargs):
        self._write("ERROR", message, **kwargs)


def get_logger(source):
    return StructuredLogger(source)
