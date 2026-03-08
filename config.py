"""Pulse pipeline configuration loader.

Reads .env from project root and exposes a `cfg` dict with validated env vars.
Shell environment takes precedence over .env file values.
"""

import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
WORKSPACE = PROJECT_ROOT / "workspace"
LOGS_DIR = PROJECT_ROOT / "logs"

_ENV_FILE = PROJECT_ROOT / ".env"

_REQUIRED = [
    "OPENROUTER_API_KEY_PULSE",
    "TWITTERAPI_KEY",
    "DISCORD_BOT_TOKEN",
    "DISCORD_CHANNEL_ID",
]

# Optional env vars — loaded if present, not required to start
_OPTIONAL = [
    "NOVA_QUEUE_REPO_URL",
    "DISCORD_GUILD_ID",
]


def _parse_env_file(path: Path) -> dict[str, str]:
    """Parse a .env file into a dict. Skips comments and blank lines."""
    values = {}
    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" not in line:
                    continue
                key, _, val = line.partition("=")
                key = key.strip()
                val = val.strip()
                if val and val[0] == val[-1] and val[0] in ('"', "'"):
                    val = val[1:-1]
                values[key] = val
    except FileNotFoundError:
        print(f"[pulse/config] .env file not found: {path}", file=sys.stderr)
    return values


def load() -> dict[str, str] | None:
    """Load config from .env, validate required vars. Returns dict or None."""
    file_vars = _parse_env_file(_ENV_FILE)

    # Shell env takes precedence over .env file
    resolved = {}
    for key in _REQUIRED:
        resolved[key] = os.environ.get(key) or file_vars.get(key, "")

    missing = [k for k, v in resolved.items() if not v]
    if missing:
        print(
            f"[pulse/config] Missing or empty env vars: {', '.join(missing)}",
            file=sys.stderr,
        )
        return None

    # Load optional vars if present
    for key in _OPTIONAL:
        resolved[key] = os.environ.get(key) or file_vars.get(key, "")

    return resolved


cfg = load()
