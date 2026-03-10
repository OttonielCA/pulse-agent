#!/usr/bin/env python3
"""Direct brief generator — fetch a single tweet by URL and push a brief to git-agents-sync.

Usage:
    python scripts/direct_brief/run_direct_brief.py --url <twitter_url> [--type tweet|thread|article]
"""

import argparse
import json
import sys
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from config import cfg, WORKSPACE
from scripts.direct_brief.fetch_tweet import parse_tweet_url, fetch_tweet_by_id, expand_by_type
from scripts.enricher.enrich import enrich_tweet
from scripts.scribe.brief import call_llm_briefs
from scripts.scribe.template import render_brief, make_filename
from scripts.git_agent.git_sync import (
    init_repo, has_remote, add_remote,
    stage_file, commit, pull_rebase, push,
)


def main():
    parser = argparse.ArgumentParser(description="Generate a direct brief from a tweet URL")
    parser.add_argument("--url", required=True, help="Twitter/X status URL")
    parser.add_argument("--type", dest="content_type", default="tweet",
                        choices=["tweet", "article"],
                        help="Content type")
    args = parser.parse_args()

    try:
        # 1. Parse tweet ID
        tweet_id = parse_tweet_url(args.url)
        if not tweet_id:
            print(json.dumps({"ok": False, "error": "Could not extract tweet ID from URL"}))
            sys.exit(1)

        # 2. Load config
        if not cfg:
            print(json.dumps({"ok": False, "error": "Config load failed — check .env"}))
            sys.exit(1)

        twitter_api_key = cfg["TWITTERAPI_KEY"]
        openrouter_api_key = cfg["OPENROUTER_API_KEY_PULSE"]
        nova_queue_repo_url = cfg.get("NOVA_QUEUE_REPO_URL", "")

        # 3. Fetch tweet
        tweet = fetch_tweet_by_id(twitter_api_key, tweet_id)
        if tweet is None:
            print(json.dumps({"ok": False, "error": "Tweet not found (deleted or private)"}))
            sys.exit(1)

        # 4. Expand based on type
        expand_by_type(twitter_api_key, tweet, args.content_type)

        # 5. Enrich engagement metrics
        enrich_tweet(tweet)

        # 6. Synthesize defaults
        tweet["_niche"] = "AI"
        tweet["_style"] = args.content_type
        tweet["_query_id"] = "direct_brief"
        tweet["_composite_score"] = 80
        tweet["_virality_score"] = 0
        tweet["_engagement_percentile"] = 0
        tweet["_format_match_score"] = 0

        # 7. Generate brief via LLM
        results = call_llm_briefs([tweet], openrouter_api_key)
        brief = results[0]

        # 8. Render markdown
        markdown = render_brief(tweet, brief)

        # 9. Build filename and week folder
        filename = make_filename(80, brief["slug"])
        today = date.today()
        week_num = today.isocalendar().week
        folder = WORKSPACE / "git-agents-sync" / "pulse-briefs" / f"week-{week_num}_{today.isoformat()}"
        folder.mkdir(parents=True, exist_ok=True)

        # 10. Write markdown file
        out_path = folder / filename
        out_path.write_text(markdown, encoding="utf-8")

        # 11. Git sync
        repo_path = str(WORKSPACE / "git-agents-sync")
        init_repo(repo_path)
        if not has_remote(repo_path):
            if nova_queue_repo_url:
                add_remote(repo_path, nova_queue_repo_url)

        stage_file(repo_path, str(out_path))
        commit(repo_path, f"Pulse direct brief: {filename} (via /brief)")
        pull_rebase(repo_path)
        ok, err = push(repo_path)
        if not ok:
            raise RuntimeError(f"Git push failed: {err}")

        print(json.dumps({"ok": True, "title": brief["title"], "filename": filename}))
        sys.exit(0)

    except Exception as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        sys.exit(1)


if __name__ == "__main__":
    main()
