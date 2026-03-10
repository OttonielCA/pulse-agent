#!/usr/bin/env python3
"""Phase 6 Reporter — compile and send pipeline summaries to Discord.

Sends the message directly via the Discord HTTP API using the bot token.
Also writes the message to workspace/discord_outbox.json as a backup record.

Usage:
    python3 scripts/reporter/run_reporter.py                # Summary mode
    python3 scripts/reporter/run_reporter.py --test          # Test/ping message
    python3 scripts/reporter/run_reporter.py --heartbeat-fail  # Heartbeat alert
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from datetime import datetime

import requests

from config import cfg, WORKSPACE
from lib.logger import get_logger
from scripts.reporter.discord_notify import (
    compile_heartbeat_fail,
    compile_summary,
    compile_test,
)

RAW_FILE = os.path.join(WORKSPACE, "raw_results.json")
SCORED_FILE = os.path.join(WORKSPACE, "scored_results.json")
NOVA_QUEUE = os.path.join(WORKSPACE, "git-agents-sync", "pulse-briefs")
OUTBOX_FILE = os.path.join(WORKSPACE, "discord_outbox.json")

log = get_logger("pulse/reporter")


def send_discord(message: str) -> bool:
    """Send message to Discord channel via HTTP API. Returns True on success."""
    token = (cfg or {}).get("DISCORD_BOT_TOKEN", "") or os.environ.get("DISCORD_BOT_TOKEN", "")
    channel_id = (cfg or {}).get("DISCORD_CHANNEL_ID", "") or os.environ.get("DISCORD_CHANNEL_ID", "")
    if not token or not channel_id:
        print("[reporter] Discord credentials not available — skipping send", file=sys.stderr)
        log.warn("Discord send skipped — missing credentials")
        return False
    url = f"https://discord.com/api/v10/channels/{channel_id}/messages"
    headers = {"Authorization": f"Bot {token}", "Content-Type": "application/json"}
    try:
        resp = requests.post(url, headers=headers, json={"content": message}, timeout=10)
        if resp.status_code in (200, 201):
            log.info("Discord message sent", channel=channel_id)
            return True
        else:
            print(f"[reporter] Discord API error: {resp.status_code} {resp.text}", file=sys.stderr)
            log.error("Discord send failed", status=resp.status_code, body=resp.text[:200])
            return False
    except Exception as e:
        print(f"[reporter] Discord send exception: {e}", file=sys.stderr)
        log.error("Discord send exception", error=str(e))
        return False


def write_outbox(message: str, msg_type: str) -> str:
    """Write compiled message to outbox JSON as a backup record. Returns path."""
    outbox = {
        "generated_at": datetime.now().isoformat(),
        "type": msg_type,
        "message": message,
    }
    os.makedirs(os.path.dirname(OUTBOX_FILE), exist_ok=True)
    with open(OUTBOX_FILE, "w") as f:
        json.dump(outbox, f, indent=2)
    return OUTBOX_FILE


def load_raw_count() -> int:
    """Load total unique content count from raw_results.json."""
    if not os.path.exists(RAW_FILE):
        return 0
    with open(RAW_FILE) as f:
        data = json.load(f)
    return data.get("total_unique", 0)


def load_scored_stats() -> dict | None:
    """Load scored_results.json and extract pipeline stats."""
    if not os.path.exists(SCORED_FILE):
        return None
    with open(SCORED_FILE) as f:
        data = json.load(f)
    stats = data.get("scoring_stats", {})
    tweets = data.get("tweets", [])
    return {
        "raw_count": load_raw_count(),
        "phase1_count": stats.get("total_input", 0),
        "above_threshold": stats.get("above_threshold", len(tweets)),
        "threshold": stats.get("score_threshold", 75),
        "tweets": tweets,
    }


def count_briefs() -> int:
    """Count .md files in the latest git-agents-sync week folder."""
    if not os.path.isdir(NOVA_QUEUE):
        return 0
    folders = sorted(os.listdir(NOVA_QUEUE))
    if not folders:
        return 0
    latest = os.path.join(NOVA_QUEUE, folders[-1])
    if not os.path.isdir(latest):
        return 0
    return len([f for f in os.listdir(latest) if f.endswith(".md")])


def main():
    if "--test" in sys.argv:
        msg = compile_test()
        write_outbox(msg, "test")
        print(msg)
        sent = send_discord(msg)
        log.info("Test message sent", discord=sent)
        return

    if "--heartbeat-fail" in sys.argv:
        msg = compile_heartbeat_fail()
        write_outbox(msg, "heartbeat_fail")
        print(msg)
        sent = send_discord(msg)
        log.info("Heartbeat fail sent", discord=sent)
        return

    # Summary mode (default)
    stats = load_scored_stats()
    if not stats:
        err = "scored_results.json not found — nothing to report"
        print(f"[reporter] {err}", file=sys.stderr)
        log.warn(err)
        sys.exit(1)

    brief_count = count_briefs()
    msg = compile_summary(stats, brief_count)
    write_outbox(msg, "summary")
    print(msg)
    sent = send_discord(msg)
    log.info("Summary sent", discord=sent, briefs=brief_count)


if __name__ == "__main__":
    main()
