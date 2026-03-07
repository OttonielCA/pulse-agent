#!/usr/bin/env python3
"""Phase 3.5 Expander — enrich approved tweets with full thread/article context.

Runs after the Analyzer and before the Scorer. For each approved tweet:
  - If it's a thread starter: fetches all replies and concatenates into _full_text
  - If it's an X Article: fetches full article body into _full_text
  - Otherwise: _full_text = text (passthrough)

This gives the Scorer and Scribe full content context instead of just the first tweet.

Input:  workspace/phase1_approved.json
Output: workspace/expanded_results.json
"""

import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from datetime import datetime

from config import cfg, WORKSPACE
from lib.logger import get_logger
from scripts.scout.threads import is_thread_starter, fetch_thread
from scripts.scout.articles import is_article_tweet, fetch_article

INPUT_FILE = os.path.join(WORKSPACE, "phase1_approved.json")
OUTPUT_FILE = os.path.join(WORKSPACE, "expanded_results.json")

log = get_logger("pulse/expander")


def build_thread_text(tweet: dict, thread_data: dict) -> str:
    """Concatenate root tweet + all reply texts into a single string."""
    parts = [(tweet.get("text") or "").strip()]
    for reply in thread_data.get("replies", []):
        t = (reply.get("text") or "").strip()
        if t and t not in parts:
            parts.append(t)
    return "\n\n".join(p for p in parts if p)


def build_article_text(tweet: dict, article_data: dict) -> str:
    """Extract article body from API response, falling back to tweet text."""
    content = article_data.get("article_content", {})
    # Try common field names the API might return
    body = (
        content.get("content")
        or content.get("body")
        or content.get("text")
        or content.get("articleText")
        or content.get("article", {}).get("content")
        or content.get("article", {}).get("body")
        or ""
    )
    if body:
        tweet_text = (tweet.get("text") or "").strip()
        return f"{tweet_text}\n\n{body.strip()}" if tweet_text else body.strip()
    return (tweet.get("text") or "").strip()


def expand_tweets(tweets: list[dict], api_key: str) -> tuple[int, int, int]:
    """
    Add _full_text to each tweet in-place.
    Returns (thread_count, article_count, passthrough_count).
    """
    threads_expanded = 0
    articles_expanded = 0
    passthrough = 0

    for tw in tweets:
        tweet_id = tw.get("id")

        # Try thread first
        if is_thread_starter(tw):
            thread_data = fetch_thread(api_key, tweet_id)
            if thread_data and thread_data.get("replies"):
                tw["_full_text"] = build_thread_text(tw, thread_data)
                tw["_content_type"] = "thread"
                threads_expanded += 1
                log.info("Thread expanded", tweet_id=tweet_id,
                         replies=len(thread_data["replies"]))
                time.sleep(0.3)
                continue

        # Try article
        if is_article_tweet(tw):
            article_data = fetch_article(api_key, tweet_id)
            if article_data:
                full_text = build_article_text(tw, article_data)
                if len(full_text) > len(tw.get("text", "")):
                    tw["_full_text"] = full_text
                    tw["_content_type"] = "article"
                    articles_expanded += 1
                    log.info("Article expanded", tweet_id=tweet_id)
                    time.sleep(0.3)
                    continue

        # Passthrough — use existing text
        tw["_full_text"] = (tw.get("text") or "").strip()
        tw["_content_type"] = "tweet"
        passthrough += 1

    return threads_expanded, articles_expanded, passthrough


def main():
    if not cfg:
        print("[expander] Config load failed — check .env", file=sys.stderr)
        sys.exit(1)

    api_key = cfg["TWITTERAPI_KEY"]

    with open(INPUT_FILE) as f:
        data = json.load(f)
    tweets = data["tweets"]
    print(f"[expander] Loaded {len(tweets)} approved tweets")
    log.info("Expander started", count=len(tweets))

    threads, articles, passthrough = expand_tweets(tweets, api_key)

    print(f"[expander] Expanded: {threads} threads, {articles} articles, {passthrough} passthroughs")
    log.info("Expansion complete", threads=threads, articles=articles, passthrough=passthrough)

    output = {
        "generated_at": datetime.now().isoformat(),
        "source": "phase1_approved.json",
        "expansion_stats": {
            "total": len(tweets),
            "threads_expanded": threads,
            "articles_expanded": articles,
            "passthrough": passthrough,
        },
        "tweets": tweets,
    }

    with open(OUTPUT_FILE, "w") as f:
        json.dump(output, f, indent=2)

    print(f"[expander] Saved → {OUTPUT_FILE}")
    log.info("Saved expanded_results.json", path=OUTPUT_FILE)


if __name__ == "__main__":
    main()
