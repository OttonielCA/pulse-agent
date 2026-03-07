#!/usr/bin/env python3
"""Main entry — reads raw_results.json, enriches, saves enriched_results.json."""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from config import cfg, WORKSPACE
from lib.logger import get_logger
from scripts.enricher.enrich import enrich_tweet
from scripts.enricher.user_info import fill_missing_followers

log = get_logger("pulse/enricher")

RAW_PATH = os.path.join(WORKSPACE, "raw_results.json")
OUT_PATH = os.path.join(WORKSPACE, "enriched_results.json")


def main():
    if not cfg:
        print("Config failed to load", file=sys.stderr)
        sys.exit(1)

    # Load raw results
    with open(RAW_PATH) as f:
        data = json.load(f)

    tweets = data.get("tweets", [])
    threads = data.get("threads", [])
    articles = data.get("articles", [])

    print(f"Loaded {len(tweets)} tweets, {len(threads)} threads, {len(articles)} articles")

    # Fill missing followers (fallback — likely none needed)
    all_tweets = list(tweets)
    for thread in threads:
        all_tweets.extend(thread.get("tweets", []))

    lookups = fill_missing_followers(cfg["TWITTERAPI_KEY"], all_tweets)
    print(f"Follower lookups needed: {lookups}")
    log.info("Follower lookups done", lookups=lookups)

    # Enrich all tweets
    for tweet in tweets:
        enrich_tweet(tweet)

    for thread in threads:
        for tweet in thread.get("tweets", []):
            enrich_tweet(tweet)

    # Compute stats
    scores = [t["_engagement_score"] for t in tweets]
    if scores:
        score_min = round(min(scores), 2)
        score_max = round(max(scores), 2)
        score_avg = round(sum(scores) / len(scores), 2)
    else:
        score_min = score_max = score_avg = 0

    stats = {
        "total_enriched": len(tweets),
        "follower_lookups_needed": lookups,
        "engagement_score_min": score_min,
        "engagement_score_max": score_max,
        "engagement_score_avg": score_avg,
    }

    data["enrichment_stats"] = stats

    # Save
    with open(OUT_PATH, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    print(f"\nEnriched {len(tweets)} tweets → {OUT_PATH}")
    print(f"Engagement scores: min={score_min}, max={score_max}, avg={score_avg}")
    log.info("Enrichment complete", **stats)

    # Show sample
    if tweets:
        sample = tweets[0]
        print(f"\nSample enriched tweet (id={sample['id']}):")
        print(f"  _followers:        {sample['_followers']}")
        print(f"  _viral_ratio:      {sample['_viral_ratio']}")
        print(f"  _retweet_ratio:    {sample['_retweet_ratio']}")
        print(f"  _engagement_score: {sample['_engagement_score']}")


if __name__ == "__main__":
    main()
