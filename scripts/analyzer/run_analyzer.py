#!/usr/bin/env python3
"""Phase 3 Analyzer — filter enriched tweets down to high-quality viral content.

Usage:
    python3 scripts/analyzer/run_analyzer.py           # Normal: filter + save batches
    python3 scripts/analyzer/run_analyzer.py --full     # Full: filter + LLM verdicts + save (no subagent)
    python3 scripts/analyzer/run_analyzer.py --test     # Test: same as --full
    python3 scripts/analyzer/run_analyzer.py --finalize  # Apply subagent verdicts
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from datetime import datetime

from config import cfg, WORKSPACE
from lib.logger import get_logger
from scripts.analyzer.filters import apply_hard_filters
from scripts.analyzer.metrics import compute_metrics
from scripts.analyzer.quality_gate import (
    apply_verdicts,
    load_verdicts,
    prepare_review_batches,
    save_review_batch,
    test_llm_verdicts,
)

VIRALITY_THRESHOLD = 50
INPUT_FILE = os.path.join(WORKSPACE, "enriched_results.json")
OUTPUT_FILE = os.path.join(WORKSPACE, "phase1_approved.json")

log = get_logger("pulse/analyzer")


def load_enriched() -> list[dict]:
    with open(INPUT_FILE) as f:
        data = json.load(f)
    return data["tweets"]


def run_hard_filters(tweets: list[dict]) -> tuple[list[dict], dict[str, int]]:
    """Apply hard filters. Returns (passed, rejection_counts)."""
    passed = []
    rejections: dict[str, int] = {}
    for tw in tweets:
        ok, reason = apply_hard_filters(tw)
        if ok:
            passed.append(tw)
        else:
            rejections[reason] = rejections.get(reason, 0) + 1
    return passed, rejections


def run_metrics_and_threshold(
    tweets: list[dict],
) -> tuple[list[dict], int]:
    """Compute metrics, apply virality threshold. Returns (passed, rejected_count)."""
    for tw in tweets:
        compute_metrics(tw)

    passed = [tw for tw in tweets if tw["_virality_score"] >= VIRALITY_THRESHOLD]
    rejected = len(tweets) - len(passed)
    return passed, rejected


def save_output(
    tweets: list[dict],
    total_input: int,
    hard_passed: int,
    hard_rejections: dict[str, int],
    virality_passed: int,
    virality_rejected: int,
    llm_kept: int = 0,
    llm_rejected: int = 0,
) -> None:
    output = {
        "generated_at": datetime.now().isoformat(),
        "source": "enriched_results.json",
        "filter_stats": {
            "total_input": total_input,
            "hard_filter_passed": hard_passed,
            "hard_filter_rejected": total_input - hard_passed,
            "virality_passed": virality_passed,
            "virality_rejected": virality_rejected,
            "llm_kept": llm_kept,
            "llm_rejected": llm_rejected,
            "final_approved": len(tweets),
        },
        "rejection_reasons": {
            **hard_rejections,
            "low_virality_score": virality_rejected,
            "llm_rejected": llm_rejected,
        },
        "virality_score_threshold": VIRALITY_THRESHOLD,
        "tweets": tweets,
    }
    with open(OUTPUT_FILE, "w") as f:
        json.dump(output, f, indent=2)
    log.info("Saved phase1_approved.json", count=len(tweets))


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

    print(f"[analyzer] Mode: {mode}")

    # --- Finalize mode: just apply verdicts ---
    if mode == "finalize":
        import traceback
        logpath = os.path.join(WORKSPACE, "phase3_finalize.log")
        with open(logpath, "w") as dbg:
            try:
                dbg.write(f"[finalize] started at {datetime.now().isoformat()}\n")
                dbg.write(f"[finalize] WORKSPACE={WORKSPACE}\n")
                dbg.write(f"[finalize] OUTPUT_FILE={OUTPUT_FILE}\n")
                dbg.write(f"[finalize] cwd={os.getcwd()}\n")

                # Load metric-filtered tweets from review batches
                batches_dir = os.path.join(WORKSPACE, "review_batches")
                dbg.write(f"[finalize] batches_dir={batches_dir} exists={os.path.isdir(batches_dir)}\n")
                if os.path.isdir(batches_dir):
                    dbg.write(f"[finalize] batch files: {sorted(os.listdir(batches_dir))}\n")

                all_tweets = []
                for fname in sorted(os.listdir(batches_dir)):
                    if fname.endswith(".json"):
                        with open(os.path.join(batches_dir, fname)) as f:
                            all_tweets.extend(json.load(f))
                dbg.write(f"[finalize] loaded {len(all_tweets)} tweets from batches\n")

                # We need full tweet data — reload from enriched and match
                dbg.write(f"[finalize] INPUT_FILE={INPUT_FILE} exists={os.path.isfile(INPUT_FILE)}\n")
                enriched = load_enriched()
                enriched_map = {tw["id"]: tw for tw in enriched}
                dbg.write(f"[finalize] enriched tweets loaded: {len(enriched)}\n")

                # Re-compute metrics on the full tweets
                batch_ids = {tw["id"] for tw in all_tweets}
                metric_tweets = []
                for tid in batch_ids:
                    if tid in enriched_map:
                        compute_metrics(enriched_map[tid])
                        metric_tweets.append(enriched_map[tid])
                dbg.write(f"[finalize] metric_tweets matched: {len(metric_tweets)} / {len(batch_ids)} batch IDs\n")

                verdicts_path = os.path.join(WORKSPACE, "review_verdicts.json")
                dbg.write(f"[finalize] verdicts file exists={os.path.isfile(verdicts_path)}\n")
                verdicts = load_verdicts()
                dbg.write(f"[finalize] verdicts loaded: {len(verdicts)} entries\n")

                kept, rejected = apply_verdicts(metric_tweets, verdicts)
                dbg.write(f"[finalize] verdicts applied: {len(kept)} kept, {len(rejected)} rejected\n")
                print(f"[analyzer] Verdicts applied: {len(kept)} kept, {len(rejected)} rejected")

                # We don't have exact hard filter stats in finalize — use approximations
                total = len(enriched)
                save_output(
                    kept, total,
                    hard_passed=len(metric_tweets),
                    hard_rejections={},
                    virality_passed=len(metric_tweets),
                    virality_rejected=0,
                    llm_kept=len(kept),
                    llm_rejected=len(rejected),
                )

                output_exists = os.path.isfile(OUTPUT_FILE)
                dbg.write(f"[finalize] save_output done, file exists={output_exists}\n")
                if output_exists:
                    dbg.write(f"[finalize] output size={os.path.getsize(OUTPUT_FILE)} bytes\n")
                print(f"[analyzer] Final approved: {len(kept)}")
                dbg.write(f"[finalize] SUCCESS\n")
            except Exception as e:
                dbg.write(f"[finalize] EXCEPTION: {e}\n")
                dbg.write(traceback.format_exc())
                print(f"[analyzer] FINALIZE ERROR: {e}", file=sys.stderr)
                raise
        return

    # --- Normal + Test: full pipeline ---
    tweets = load_enriched()
    total_input = len(tweets)
    print(f"[analyzer] Loaded {total_input} tweets")

    # Hard filters
    hard_passed, hard_rejections = run_hard_filters(tweets)
    print(f"[analyzer] Hard filters: {len(hard_passed)} passed, "
          f"{total_input - len(hard_passed)} rejected")
    for reason, count in sorted(hard_rejections.items()):
        print(f"  - {reason}: {count}")
    log.info("Hard filters done", passed=len(hard_passed),
             rejections=hard_rejections)

    # Metrics + virality threshold
    virality_passed, virality_rejected = run_metrics_and_threshold(hard_passed)
    print(f"[analyzer] Virality threshold (>={VIRALITY_THRESHOLD}): "
          f"{len(virality_passed)} passed, {virality_rejected} rejected")
    log.info("Virality filter done", passed=len(virality_passed),
             rejected=virality_rejected)

    # Prepare review batches
    batches = prepare_review_batches(virality_passed)
    for i, batch in enumerate(batches):
        path = save_review_batch(batch, i)
        print(f"[analyzer] Saved batch {i} → {path}")

    if mode == "normal":
        print(f"\n[analyzer] {len(batches)} review batches saved. "
              "Subagent handles quality review.")
        return

    # --- Full mode: LLM verdicts ---
    print(f"\n[analyzer] Full mode: calling LLM for quality verdicts...")
    api_key = cfg["OPENROUTER_API_KEY_PULSE"]
    verdicts = test_llm_verdicts(batches, api_key)
    kept, rejected = apply_verdicts(virality_passed, verdicts)
    keep_count = len(kept)
    reject_count = len(rejected)

    print(f"[analyzer] LLM verdicts: {keep_count} KEEP, {reject_count} REJECT")

    save_output(
        kept, total_input,
        hard_passed=len(hard_passed),
        hard_rejections=hard_rejections,
        virality_passed=len(virality_passed),
        virality_rejected=virality_rejected,
        llm_kept=keep_count,
        llm_rejected=reject_count,
    )

    # Show sample
    if kept:
        sample = kept[0]
        print(f"\n[analyzer] Sample approved tweet (virality={sample['_virality_score']}):")
        print(f"  @{sample.get('author',{}).get('userName','?')}: "
              f"{sample.get('text','')[:120]}...")

    print(f"\n[analyzer] DONE — {keep_count} tweets → phase1_approved.json")


if __name__ == "__main__":
    main()
