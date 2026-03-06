"""Prepare review batches for subagent and process verdicts."""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from config import WORKSPACE

REVIEW_BATCHES_DIR = os.path.join(WORKSPACE, "review_batches")
VERDICTS_PATH = os.path.join(WORKSPACE, "review_verdicts.json")

REVIEW_PROMPT = """Review each tweet below. For each, respond KEEP or REJECT on a separate line.
KEEP: informative, educational, actionable insight, data/analysis, original take, story
REJECT: engagement bait, meme/shitpost, no substance, generic motivation, pure self-promo

{batch_text}"""


def prepare_review_batches(tweets: list[dict], batch_size: int = 20) -> list[dict]:
    """Split tweets into batches formatted for subagent review."""
    batches = []
    for i in range(0, len(tweets), batch_size):
        chunk = tweets[i : i + batch_size]
        lines = []
        for j, tw in enumerate(chunk, 1):
            author = tw.get("author", {}).get("userName", "?")
            lines.append(
                f"[{j}] @{author} | followers:{tw.get('_followers',0)} "
                f"views:{tw.get('viewCount',0)} eng_score:{tw.get('_engagement_score',0)} "
                f"virality:{tw.get('_virality_score',0)} "
                f"niche:{tw.get('_niche','?')} style:{tw.get('_style','?')}\n"
                f"{tw.get('text','')[:500]}\n"
            )
        batches.append({
            "tweet_ids": [tw["id"] for tw in chunk],
            "batch_text": "\n---\n".join(lines),
            "tweets": chunk,
        })
    return batches


def save_review_batch(batch: dict, batch_num: int) -> str:
    """Write a batch to workspace/review_batches/batch_N.json. Returns path."""
    os.makedirs(REVIEW_BATCHES_DIR, exist_ok=True)
    path = os.path.join(REVIEW_BATCHES_DIR, f"batch_{batch_num}.json")
    slim = []
    for tw in batch["tweets"]:
        slim.append({
            "id": tw["id"],
            "text": (tw.get("text") or "")[:500],
            "author": tw.get("author", {}).get("userName", "?"),
            "_followers": tw.get("_followers", 0),
            "viewCount": tw.get("viewCount", 0),
            "_engagement_score": tw.get("_engagement_score", 0),
            "_virality_score": tw.get("_virality_score", 0),
            "_niche": tw.get("_niche", "?"),
            "_style": tw.get("_style", "?"),
        })
    with open(path, "w") as f:
        json.dump(slim, f, indent=2)
    return path


def load_verdicts(verdicts_path: str = VERDICTS_PATH) -> dict[str, str]:
    """Read subagent verdict file: {tweet_id: 'KEEP'|'REJECT'}."""
    with open(verdicts_path) as f:
        return json.load(f)


def apply_verdicts(
    tweets: list[dict], verdicts: dict[str, str]
) -> tuple[list[dict], list[dict]]:
    """Patch _quality_verdict onto tweets. Returns (kept, rejected)."""
    kept, rejected = [], []
    for tw in tweets:
        verdict = verdicts.get(tw["id"], "KEEP").upper()
        tw["_quality_verdict"] = verdict
        if verdict == "KEEP":
            kept.append(tw)
        else:
            rejected.append(tw)
    return kept, rejected


def test_llm_verdicts(
    batches: list[dict], api_key: str, model: str = "x-ai/grok-4.1-fast"
) -> dict[str, str]:
    """Call OpenRouter to simulate subagent quality review (test mode only)."""
    import urllib.request

    all_verdicts = {}

    for batch in batches:
        prompt = REVIEW_PROMPT.format(batch_text=batch["batch_text"])
        payload = json.dumps({
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.3,
            "max_tokens": 1000,
        }).encode()

        req = urllib.request.Request(
            "https://openrouter.ai/api/v1/chat/completions",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read())

        content = result["choices"][0]["message"]["content"].strip()
        lines = [l.strip().upper() for l in content.splitlines() if l.strip()]

        for i, tweet_id in enumerate(batch["tweet_ids"]):
            if i < len(lines):
                verdict = "KEEP" if "KEEP" in lines[i] else "REJECT"
            else:
                verdict = "KEEP"  # default if LLM didn't respond for this tweet
            all_verdicts[tweet_id] = verdict

    return all_verdicts
