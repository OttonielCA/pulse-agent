#!/usr/bin/env python3
"""Phase 4 Scorer — evaluate tweets for scriptability and filter by composite score.

Usage:
    python3 scripts/scorer/run_scorer.py           # Normal: compute percentiles + format match, save batches
    python3 scripts/scorer/run_scorer.py --full     # Full: local scores + trends + LLM scoring + save (no subagent)
    python3 scripts/scorer/run_scorer.py --test     # Test: same as --full
    python3 scripts/scorer/run_scorer.py --finalize  # Merge subagent verdicts, compute composite, save
    python3 scripts/scorer/run_scorer.py --threshold 80  # Override default 75 cutoff
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from datetime import datetime

from config import cfg, WORKSPACE
from logger import get_logger
from scripts.scorer.normalize import (
    composite_score,
    compute_engagement_percentiles,
    compute_format_match_scores,
)
from scripts.scorer.scriptability import BATCH_SIZE, score_all_tweets
from scripts.scorer.trends import run_trend_scoring

DEFAULT_THRESHOLD = 75
INPUT_FILE = os.path.join(WORKSPACE, "phase1_approved.json")
OUTPUT_FILE = os.path.join(WORKSPACE, "scored_results.json")
SCORE_BATCHES_DIR = os.path.join(WORKSPACE, "score_batches")
VERDICTS_FILE = os.path.join(WORKSPACE, "score_verdicts.json")

log = get_logger("pulse/scorer")


def load_approved() -> list[dict]:
    with open(INPUT_FILE) as f:
        data = json.load(f)
    return data["tweets"]


def parse_threshold() -> int:
    """Parse --threshold N from argv."""
    for i, arg in enumerate(sys.argv):
        if arg == "--threshold" and i + 1 < len(sys.argv):
            try:
                return int(sys.argv[i + 1])
            except ValueError:
                pass
    return DEFAULT_THRESHOLD


def save_score_batches(tweets: list[dict]) -> int:
    """Save scoring batches to workspace/score_batches/. Returns batch count."""
    os.makedirs(SCORE_BATCHES_DIR, exist_ok=True)
    batch_count = 0
    for i in range(0, len(tweets), BATCH_SIZE):
        batch = tweets[i : i + BATCH_SIZE]
        slim = []
        for tw in batch:
            slim.append({
                "id": tw["id"],
                "text": (tw.get("text") or "")[:500],
                "author": tw.get("author", {}).get("userName", "?"),
                "_niche": tw.get("_niche", "?"),
                "_style": tw.get("_style", "?"),
                "_engagement_score": tw.get("_engagement_score", 0),
                "_engagement_percentile": tw.get("_engagement_percentile", 0),
                "_format_match_score": tw.get("_format_match_score", 0),
                "_trend_score": tw.get("_trend_score", 50),
            })
        path = os.path.join(SCORE_BATCHES_DIR, f"batch_{batch_count}.json")
        with open(path, "w") as f:
            json.dump(slim, f, indent=2)
        batch_count += 1
    return batch_count


def save_output(
    tweets: list[dict],
    total_input: int,
    trend_succeeded: int,
    trend_failed: int,
    llm_batches: int,
    threshold: int,
) -> None:
    above = [tw for tw in tweets if tw.get("_composite_score", 0) >= threshold]
    below_count = total_input - len(above)

    # Sort by composite descending
    above.sort(key=lambda t: t.get("_composite_score", 0), reverse=True)

    output = {
        "generated_at": datetime.now().isoformat(),
        "source": "phase1_approved.json",
        "scoring_stats": {
            "total_input": total_input,
            "trend_lookups_succeeded": trend_succeeded,
            "trend_lookups_failed": trend_failed,
            "llm_batches": llm_batches,
            "score_threshold": threshold,
            "above_threshold": len(above),
            "below_threshold": below_count,
        },
        "tweets": above,
    }
    with open(OUTPUT_FILE, "w") as f:
        json.dump(output, f, indent=2)
    log.info(
        "Saved scored_results.json",
        above_threshold=len(above),
        threshold=threshold,
    )


def apply_scores_to_tweets(
    tweets: list[dict],
    eng_percentiles: dict[str, float],
    fmt_scores: dict[str, int],
    trend_scores: dict[str, float],
    llm_scores: dict[str, dict],
) -> None:
    """Attach all score fields to tweet dicts and compute composite."""
    for tw in tweets:
        tid = tw["id"]
        tw["_engagement_percentile"] = eng_percentiles.get(tid, 0)
        tw["_format_match_score"] = fmt_scores.get(tid, 40)
        tw["_trend_score"] = trend_scores.get(tid, 50)

        llm = llm_scores.get(tid, {})
        tw["_narrative_score"] = llm.get("narrative", 50)
        tw["_info_density_score"] = llm.get("info_density", 50)
        tw["_originality_score"] = llm.get("originality", 50)

        tw["_composite_score"] = composite_score(
            tw["_narrative_score"],
            tw["_info_density_score"],
            tw["_trend_score"],
            tw["_engagement_percentile"],
            tw["_format_match_score"],
            tw["_originality_score"],
        )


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

    threshold = parse_threshold()
    print(f"[scorer] Mode: {mode} | Threshold: {threshold}")

    # --- Finalize mode ---
    if mode == "finalize":
        tweets = load_approved()
        total_input = len(tweets)
        print(f"[scorer] Loaded {total_input} tweets")

        # Compute local scores (no LLM needed)
        eng_percentiles = compute_engagement_percentiles(tweets)
        fmt_scores = compute_format_match_scores(tweets)

        # Load subagent verdicts
        with open(VERDICTS_FILE) as f:
            verdicts = json.load(f)
        print(f"[scorer] Loaded {len(verdicts)} subagent verdicts")

        # Verdicts contain: {tweet_id: {narrative, info_density, originality, format_match, trend_score}}
        llm_scores = {}
        trend_scores = {}
        for tid, v in verdicts.items():
            llm_scores[tid] = {
                "narrative": v.get("narrative", 50),
                "info_density": v.get("info_density", 50),
                "originality": v.get("originality", 50),
                "format_match": v.get("format_match", 50),
            }
            trend_scores[tid] = v.get("trend_score", 50)

        apply_scores_to_tweets(tweets, eng_percentiles, fmt_scores, trend_scores, llm_scores)

        above = [tw for tw in tweets if tw["_composite_score"] >= threshold]
        save_output(tweets, total_input, 0, 0, 0, threshold)
        print(f"[scorer] Final: {len(above)} tweets above threshold {threshold}")
        return

    # --- Normal + Test: load and compute local scores ---
    tweets = load_approved()
    total_input = len(tweets)
    print(f"[scorer] Loaded {total_input} tweets")

    eng_percentiles = compute_engagement_percentiles(tweets)
    fmt_scores = compute_format_match_scores(tweets)

    # Attach local scores
    for tw in tweets:
        tw["_engagement_percentile"] = eng_percentiles.get(tw["id"], 0)
        tw["_format_match_score"] = fmt_scores.get(tw["id"], 40)

    print(f"[scorer] Computed engagement percentiles + format match scores")
    log.info("Local scores computed", total=total_input)

    if mode == "normal":
        api_key = cfg["OPENROUTER_API_KEY_PULSE"]
        print(f"[scorer] Running trend scoring (pytrends + LLM keyword extraction)...")
        trend_scores, trend_ok, trend_fail = run_trend_scoring(tweets, api_key)
        print(f"[scorer] Trends: {trend_ok} succeeded, {trend_fail} failed")
        log.info("Trend scoring done", succeeded=trend_ok, failed=trend_fail)

        for tw in tweets:
            tw["_trend_score"] = trend_scores.get(tw["id"], 50)

        batch_count = save_score_batches(tweets)
        print(f"[scorer] Saved {batch_count} scoring batches → {SCORE_BATCHES_DIR}")
        print(f"[scorer] Subagent handles LLM scoring.")
        return

    # --- Full mode: complete pipeline ---
    api_key = cfg["OPENROUTER_API_KEY_PULSE"]

    # Trend scoring
    print(f"[scorer] Running trend scoring (pytrends + LLM keyword extraction)...")
    trend_scores, trend_ok, trend_fail = run_trend_scoring(tweets, api_key)
    print(f"[scorer] Trends: {trend_ok} succeeded, {trend_fail} failed")
    log.info("Trend scoring done", succeeded=trend_ok, failed=trend_fail)

    # LLM scriptability scoring
    print(f"[scorer] Running LLM scriptability scoring...")
    llm_scores = score_all_tweets(tweets, api_key)
    llm_batches = (total_input + BATCH_SIZE - 1) // BATCH_SIZE
    print(f"[scorer] LLM scoring done ({llm_batches} batches)")
    log.info("LLM scoring done", batches=llm_batches)

    # Apply all scores + compute composite
    apply_scores_to_tweets(tweets, eng_percentiles, fmt_scores, trend_scores, llm_scores)

    # Filter and save
    above = [tw for tw in tweets if tw["_composite_score"] >= threshold]
    save_output(tweets, total_input, trend_ok, trend_fail, llm_batches, threshold)

    # Summary
    if above:
        scores = [tw["_composite_score"] for tw in above]
        print(f"\n[scorer] Results: {len(above)} tweets >= {threshold}")
        print(f"  Score range: {min(scores):.1f} - {max(scores):.1f}")
        print(f"  Avg: {sum(scores)/len(scores):.1f}")

        # Show top tweet
        top = max(above, key=lambda t: t["_composite_score"])
        print(f"\n[scorer] Top tweet (composite={top['_composite_score']}):")
        print(f"  @{top.get('author',{}).get('userName','?')}")
        print(f"  narrative={top['_narrative_score']} info={top['_info_density_score']} "
              f"trend={top['_trend_score']} eng%={top['_engagement_percentile']} "
              f"fmt={top['_format_match_score']} orig={top['_originality_score']}")
        print(f"  {top.get('text','')[:150]}...")
    else:
        print(f"\n[scorer] No tweets above threshold {threshold}")

    print(f"\n[scorer] DONE — {len(above)} tweets → scored_results.json")


if __name__ == "__main__":
    main()
