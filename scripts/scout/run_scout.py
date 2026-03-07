#!/usr/bin/env python3
"""Scout agent — main entry point. Runs all search queries, deduplicates,
expands threads and articles, saves workspace/raw_results.json."""

import argparse
import json
import os
import sys
import time
from collections import Counter
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from config import cfg, WORKSPACE
from lib.logger import get_logger
from scripts.scout import queries
from scripts.scout import search as search_mod
from scripts.scout import threads as threads_mod
from scripts.scout import articles as articles_mod

log = get_logger("pulse/scout")


def deduplicate(tweets):
    """Remove duplicate tweets by ID, keeping first occurrence."""
    seen = set()
    unique = []
    for t in tweets:
        tid = t.get("id")
        if tid and tid not in seen:
            seen.add(tid)
            unique.append(t)
    return unique


def main():
    parser = argparse.ArgumentParser(description="Pulse Scout — Twitter search")
    parser.add_argument("--no-threads", action="store_true", help="Skip thread expansion")
    parser.add_argument("--no-articles", action="store_true", help="Skip article fetching")
    parser.add_argument("--max-threads", type=int, default=30)
    parser.add_argument("--max-articles", type=int, default=20)
    args = parser.parse_args()

    if cfg is None:
        print("[run_scout] Config failed — check .env", file=sys.stderr)
        sys.exit(1)

    api_key = cfg["TWITTERAPI_KEY"]

    print(f"=== Pulse Scout ===")
    print(f"Since: {queries.SINCE_DATE}")
    print(f"Queries: {len(queries.QUERIES)}")
    print()

    # Run all queries
    all_tweets = []
    query_stats = []

    for i, q in enumerate(queries.QUERIES, 1):
        print(f"  [{i}/{len(queries.QUERIES)}] {q['id']} ...", end=" ", flush=True)
        tweets = search_mod.search(api_key, q)
        all_tweets.extend(tweets)
        query_stats.append({"id": q["id"], "niche": q["niche"], "raw_count": len(tweets)})
        print(f"→ {len(tweets)} results")
        time.sleep(0.3)

    # Deduplicate
    unique = deduplicate(all_tweets)
    print(f"\nDeduplication: {len(all_tweets)} raw → {len(unique)} unique")

    # Thread expansion
    thread_data = []
    if not args.no_threads:
        print(f"\nExpanding threads (max {args.max_threads}) ...")
        thread_data = threads_mod.expand_threads(api_key, unique, max_threads=args.max_threads)
        print(f"  → {len(thread_data)} threads fetched")

    # Article expansion
    article_data = []
    if not args.no_articles:
        print(f"\nFetching articles (max {args.max_articles}) ...")
        article_data = articles_mod.expand_articles(api_key, unique, max_articles=args.max_articles)
        print(f"  → {len(article_data)} articles fetched")

    # Save output
    os.makedirs(WORKSPACE, exist_ok=True)
    out_file = os.path.join(WORKSPACE, "raw_results.json")
    output = {
        "generated_at": datetime.now().isoformat(),
        "since_date": str(queries.SINCE_DATE),
        "query_stats": query_stats,
        "total_raw": len(all_tweets),
        "total_unique": len(unique),
        "tweets": unique,
        "threads": thread_data,
        "articles": article_data,
    }

    with open(out_file, "w") as f:
        json.dump(output, f, indent=2)

    # Summary
    niche_counts = Counter(t["_niche"] for t in unique)
    style_counts = Counter(t["_style"] for t in unique)

    print(f"\n=== Scout Summary ===")
    print(f"  Queries run:     {len(queries.QUERIES)}")
    print(f"  Raw results:     {len(all_tweets)}")
    print(f"  Unique tweets:   {len(unique)}")
    print(f"  Threads:         {len(thread_data)}")
    print(f"  Articles:        {len(article_data)}")
    print(f"  Output:          {out_file}")
    print(f"\n  By niche:")
    for niche, count in sorted(niche_counts.items()):
        print(f"    {niche}: {count}")
    print(f"\n  By style:")
    for style, count in sorted(style_counts.items()):
        print(f"    {style}: {count}")

    log.info(
        "Scout run complete",
        total_raw=len(all_tweets),
        total_unique=len(unique),
        threads=len(thread_data),
        articles=len(article_data),
    )


if __name__ == "__main__":
    main()
