"""LLM-based scriptability scoring via Grok 4.1 Fast on OpenRouter.

Evaluates tweets on 4 dimensions (0-100):
  - narrative: Story arc, hook, tension, payoff for video format
  - info_density: Actionable/novel info, data points, specific insights
  - originality: Primary source / original take vs rehashing
  - format_match: How well content suits the listed target style
"""

import json
import math
import re
import time
import urllib.request

BATCH_SIZE = 8
MODEL = "x-ai/grok-4.1-fast"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

SYSTEM_PROMPT = """You are a video content strategist evaluating tweets as source material for 30-60 second short-form video scripts.

For each tweet, score these dimensions from 0-100:
1. narrative: Story arc, hook, tension, payoff for video format
2. info_density: Actionable/novel info packed in, data points, specific insights
3. originality: Primary source / original take vs rehashing common knowledge
4. format_match: How well the content suits the listed target style for video

Respond ONLY with a JSON array: [{"idx": 1, "narrative": N, "info_density": N, "originality": N, "format_match": N}, ...]"""


def format_batch(tweets: list[dict], start_idx: int = 1) -> str:
    """Format tweets for the LLM scoring prompt."""
    lines = []
    for i, tw in enumerate(tweets, start_idx):
        author = tw.get("author", {}).get("userName", "?")
        style = tw.get("_style", "?")
        niche = tw.get("_niche", "?")
        text = (tw.get("_full_text") or tw.get("text") or "")[:1500]
        lines.append(f"[{i}] @{author} | style:{style} | niche:{niche}\n{text}")
    return "\n---\n".join(lines)


def _parse_scores(text: str) -> list[dict] | None:
    """Parse JSON array from LLM response, handling markdown code blocks."""
    text = text.strip()
    # Strip markdown code fences
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    if m:
        text = m.group(1).strip()
    try:
        data = json.loads(text)
        if isinstance(data, list):
            return data
    except json.JSONDecodeError:
        pass
    return None


def _clamp(val, lo=0, hi=100):
    """Clamp a value to [lo, hi], defaulting to 50 on non-numeric."""
    try:
        v = float(val)
        return max(lo, min(hi, v))
    except (TypeError, ValueError):
        return 50


def call_llm_scoring(
    batch: list[dict], api_key: str, start_idx: int = 1
) -> list[dict]:
    """Score a single batch via OpenRouter. Returns list of score dicts."""
    user_prompt = (
        f"Score these {len(batch)} tweets:\n\n"
        f"{format_batch(batch, start_idx)}\n\n"
        f"Respond with a JSON array of {len(batch)} objects. No other text."
    )

    payload = json.dumps({
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.3,
        "max_tokens": 2000,
    }).encode()

    req = urllib.request.Request(
        OPENROUTER_URL,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        result = json.loads(resp.read())

    content = result["choices"][0]["message"]["content"]
    parsed = _parse_scores(content)

    if parsed is None:
        # Default all scores to 50 on parse failure
        return [
            {"idx": i, "narrative": 50, "info_density": 50,
             "originality": 50, "format_match": 50}
            for i in range(start_idx, start_idx + len(batch))
        ]

    # Normalize: ensure all fields present and clamped
    results = []
    for item in parsed:
        results.append({
            "idx": item.get("idx", 0),
            "narrative": _clamp(item.get("narrative")),
            "info_density": _clamp(item.get("info_density")),
            "originality": _clamp(item.get("originality")),
            "format_match": _clamp(item.get("format_match")),
        })
    return results


def score_all_tweets(
    tweets: list[dict], api_key: str
) -> dict[str, dict]:
    """Batch-score all tweets. Returns {tweet_id: {narrative, info_density, originality, format_match}}."""
    scores: dict[str, dict] = {}
    total_batches = math.ceil(len(tweets) / BATCH_SIZE)

    for batch_start in range(0, len(tweets), BATCH_SIZE):
        batch_num = batch_start // BATCH_SIZE + 1
        print(f"[scriptability] Scoring batch {batch_num}/{total_batches}...", flush=True)
        batch = tweets[batch_start : batch_start + BATCH_SIZE]
        start_idx = 1  # Always 1-indexed per batch

        try:
            batch_scores = call_llm_scoring(batch, api_key, start_idx)
        except Exception:
            # On total failure, default to 50
            batch_scores = [
                {"idx": i, "narrative": 50, "info_density": 50,
                 "originality": 50, "format_match": 50}
                for i in range(start_idx, start_idx + len(batch))
            ]

        # Map scores back to tweet IDs by position
        for i, tw in enumerate(batch):
            if i < len(batch_scores):
                s = batch_scores[i]
            else:
                s = {"narrative": 50, "info_density": 50,
                     "originality": 50, "format_match": 50}
            scores[tw["id"]] = {
                "narrative": s["narrative"],
                "info_density": s["info_density"],
                "originality": s["originality"],
                "format_match": s["format_match"],
            }

        # Rate limit between batches
        if batch_start + BATCH_SIZE < len(tweets):
            time.sleep(1)

    return scores
