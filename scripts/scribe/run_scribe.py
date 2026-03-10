#!/usr/bin/env python3
"""Phase 5 Scribe — generate Nova-ready markdown briefs from scored tweets.

Usage:
    python3 scripts/scribe/run_scribe.py           # Normal: save brief batches for subagent
    python3 scripts/scribe/run_scribe.py --full     # Full: LLM briefs + write .md files (no subagent)
    python3 scripts/scribe/run_scribe.py --test     # Test: same as --full
    python3 scripts/scribe/run_scribe.py --finalize # Merge brief_verdicts.json, write .md files
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from datetime import date

from config import cfg, WORKSPACE
from lib.logger import get_logger
from scripts.scribe.brief import BATCH_SIZE, generate_all_briefs
from scripts.scribe.template import make_filename, render_brief

INPUT_FILE = os.path.join(WORKSPACE, "scored_results.json")
BRIEF_BATCHES_DIR = os.path.join(WORKSPACE, "brief_batches")
VERDICTS_FILE = os.path.join(WORKSPACE, "brief_verdicts.json")

log = get_logger("pulse/scribe")


def output_dir() -> str:
    """Build week-based output directory path."""
    today = date.today()
    iso = today.isocalendar()
    name = f"week-{iso.week}_{today.isoformat()}"
    return os.path.join(WORKSPACE, "git-agents-sync", "pulse-briefs", name)


def load_scored() -> list[dict]:
    """Load scored tweets from Phase 4 output."""
    with open(INPUT_FILE) as f:
        data = json.load(f)
    return data["tweets"]


def save_brief_batches(tweets: list[dict]) -> int:
    """Save brief generation batches for subagent. Returns batch count."""
    os.makedirs(BRIEF_BATCHES_DIR, exist_ok=True)
    batch_count = 0
    for i in range(0, len(tweets), BATCH_SIZE):
        batch = tweets[i: i + BATCH_SIZE]
        slim = []
        for tw in batch:
            slim.append({
                "id": tw["id"],
                "text": (tw.get("text") or "")[:500],
                "author": tw.get("author", {}).get("userName", "?"),
                "_niche": tw.get("_niche", "?"),
                "_style": tw.get("_style", "?"),
                "_composite_score": tw.get("_composite_score", 0),
                "viewCount": tw.get("viewCount", 0),
                "retweetCount": tw.get("retweetCount", 0),
                "replyCount": tw.get("replyCount", 0),
                "bookmarkCount": tw.get("bookmarkCount", 0),
            })
        path = os.path.join(BRIEF_BATCHES_DIR, f"batch_{batch_count}.json")
        with open(path, "w") as f:
            json.dump(slim, f, indent=2)
        batch_count += 1
    return batch_count


def write_briefs(tweets: list[dict], briefs: dict[str, dict]) -> tuple[str, int]:
    """Render and write .md files. Returns (output_dir, count)."""
    out = output_dir()
    os.makedirs(out, exist_ok=True)

    used_filenames: set[str] = set()
    count = 0

    for tw in tweets:
        brief = briefs.get(tw["id"])
        if not brief:
            continue

        fname = make_filename(
            tw.get("_composite_score", 0),
            brief.get("slug", "topic-topic-topic"),
        )

        # Handle filename collisions
        if fname in used_filenames:
            base, ext = fname.rsplit(".", 1)
            n = 2
            while f"{base}-{n}.{ext}" in used_filenames:
                n += 1
            fname = f"{base}-{n}.{ext}"
        used_filenames.add(fname)

        md = render_brief(tw, brief)
        with open(os.path.join(out, fname), "w") as f:
            f.write(md)
        count += 1

    return out, count


def main():
    if not cfg:
        print("Config load failed — check .env", file=sys.stderr)
        sys.exit(1)

    mode = "normal"
    if "--full" in sys.argv:
        mode = "full"
    elif "--test" in sys.argv:
        mode = "full"
    elif "--finalize" in sys.argv:
        mode = "finalize"

    print(f"[scribe] Mode: {mode}")

    tweets = load_scored()
    total = len(tweets)
    print(f"[scribe] Loaded {total} scored tweets")
    log.info("Loaded scored tweets", total=total, mode=mode)

    # --- Normal mode ---
    if mode == "normal":
        batch_count = save_brief_batches(tweets)
        print(f"[scribe] Saved {batch_count} brief batches → {BRIEF_BATCHES_DIR}")
        print(f"[scribe] Subagent handles LLM brief generation.")
        return

    # --- Full mode ---
    if mode == "full":
        api_key = cfg["OPENROUTER_API_KEY_PULSE"]
        print(f"[scribe] Generating briefs via LLM ({(total + BATCH_SIZE - 1) // BATCH_SIZE} batches)...")
        briefs = generate_all_briefs(tweets, api_key)
        print(f"[scribe] Generated {len(briefs)} briefs")
        log.info("Briefs generated", count=len(briefs))

        out, count = write_briefs(tweets, briefs)
        print(f"[scribe] Wrote {count} .md files → {out}")
        log.info("Briefs written", count=count, output_dir=out)

        # Show sample
        if briefs:
            sample_id = next(iter(briefs))
            sample = briefs[sample_id]
            sample_tw = next((t for t in tweets if t["id"] == sample_id), {})
            print(f"\n[scribe] Sample brief:")
            print(f"  Title: {sample.get('title', '?')}")
            print(f"  Hook: {sample.get('hook', '?')}")
            print(f"  Slug: {sample.get('slug', '?')}")
            print(f"  Key points: {len(sample.get('key_points', []))}")
            print(f"  Author: @{sample_tw.get('author', {}).get('userName', '?')}")

        print(f"\n[scribe] DONE — {count} briefs → {out}")
        return

    # --- Finalize mode ---
    with open(VERDICTS_FILE) as f:
        verdicts = json.load(f)
    print(f"[scribe] Loaded {len(verdicts)} brief verdicts")

    out, count = write_briefs(tweets, verdicts)
    print(f"[scribe] Wrote {count} .md files → {out}")
    log.info("Finalized briefs", count=count, output_dir=out)
    print(f"\n[scribe] DONE — {count} briefs → {out}")


if __name__ == "__main__":
    main()
