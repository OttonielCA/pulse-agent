"""LLM brief generation — batched prompts via OpenRouter, JSON parsing."""

import json
import math
import re
import time
import urllib.request

from scripts.scribe.template import _sanitize_slug

BATCH_SIZE = 5
MODEL = "x-ai/grok-4.1-fast"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

SYSTEM_PROMPT = """You are a video content strategist creating briefs for 30-60 second short-form video scripts.

For each tweet, generate:
1. slug: Exactly THREE lowercase hyphenated words describing the TOPIC (NOT words copied from the tweet). Good examples: "whale-accumulation-solana", "openai-lying-users", "stanford-ai-chaos". Bad examples: "breaking-openai-just", "yeah-so-this".
2. title: Original compelling 5-10 word title written by you — do NOT copy the tweet text verbatim.
3. hook: One punchy curiosity-driven line to open a video (original writing, not copied from tweet).
4. summary: 3-5 sentence summary of the core content and why it matters.
5. key_points: Array of EXACTLY 3-6 bullet points covering the main takeaways, stats, or claims. Never fewer than 3.
6. script_angle: 2-3 sentences describing the narrative arc for a 30-60s video.
7. trend_terms: Array of 2-4 topic keywords for search/discovery.

Respond ONLY with JSON array: [{"idx": 1, "slug": "...", "title": "...", "hook": "...", "summary": "...", "key_points": [...], "script_angle": "...", "trend_terms": [...]}, ...]"""


def format_batch(tweets: list[dict], start_idx: int = 1) -> str:
    """Format tweets for the LLM brief prompt."""
    lines = []
    for i, tw in enumerate(tweets, start_idx):
        author = tw.get("author", {}).get("userName", "?")
        style = tw.get("_style", "?")
        niche = tw.get("_niche", "?")
        score = tw.get("_composite_score", 0)
        views = tw.get("viewCount", 0)
        retweets = tw.get("retweetCount", 0)
        replies = tw.get("replyCount", 0)
        bookmarks = tw.get("bookmarkCount", 0)
        text = (tw.get("_full_text") or tw.get("text") or "")[:2000]
        lines.append(
            f"[{i}] @{author} | style:{style} | niche:{niche} | score:{score}\n"
            f"views:{views} rt:{retweets} replies:{replies} bookmarks:{bookmarks}\n"
            f"{text}"
        )
    return "\n---\n".join(lines)


def _parse_briefs(text: str) -> list[dict] | None:
    """Parse JSON array from LLM response, handling markdown code blocks."""
    text = text.strip()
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


def _fallback_brief(tweet: dict) -> dict:
    """Generate minimal brief from raw tweet data when LLM fails."""
    text = tweet.get("text", "")
    first_sentence = text.split(".")[0].strip() if text else "Notable tweet"
    words = re.sub(r"[^a-z0-9\s]", "", text.lower()).split()[:3]
    slug = "-".join(words) if len(words) == 3 else "trending-topic-brief"
    return {
        "slug": _sanitize_slug(slug),
        "title": first_sentence[:60] if first_sentence else "Trending Topic",
        "hook": first_sentence or "Check this out.",
        "summary": text[:300] if text else "No summary available.",
        "key_points": [first_sentence] if first_sentence else ["Notable content"],
        "script_angle": "Present the core claim, add context, end with a takeaway.",
        "trend_terms": [tweet.get("_niche", "trending")],
    }


def call_llm_briefs(
    batch: list[dict], api_key: str, start_idx: int = 1
) -> list[dict]:
    """Generate briefs for a single batch via OpenRouter. Returns list of brief dicts."""
    user_prompt = (
        f"Generate briefs for these {len(batch)} tweets:\n\n"
        f"{format_batch(batch, start_idx)}\n\n"
        f"Respond with a JSON array of {len(batch)} objects. No other text."
    )

    payload = json.dumps({
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.5,
        "max_tokens": 4000,
    }).encode()

    req = urllib.request.Request(
        OPENROUTER_URL,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        result = json.loads(resp.read())

    content = result["choices"][0]["message"]["content"]
    parsed = _parse_briefs(content)

    if parsed is None:
        return [_fallback_brief(tw) for tw in batch]

    # Sanitize slugs in parsed results
    briefs = []
    for item in parsed:
        item["slug"] = _sanitize_slug(item.get("slug", "topic-topic-topic"))
        briefs.append(item)
    return briefs


def generate_all_briefs(
    tweets: list[dict], api_key: str
) -> dict[str, dict]:
    """Batch all tweets through LLM brief generation. Returns {tweet_id: brief_dict}."""
    briefs: dict[str, dict] = {}
    total_batches = math.ceil(len(tweets) / BATCH_SIZE)

    for batch_start in range(0, len(tweets), BATCH_SIZE):
        batch_num = batch_start // BATCH_SIZE + 1
        print(f"[scribe] Brief batch {batch_num}/{total_batches}...", flush=True)
        batch = tweets[batch_start: batch_start + BATCH_SIZE]

        try:
            batch_briefs = call_llm_briefs(batch, api_key)
        except Exception:
            batch_briefs = [_fallback_brief(tw) for tw in batch]

        for i, tw in enumerate(batch):
            if i < len(batch_briefs):
                briefs[tw["id"]] = batch_briefs[i]
            else:
                briefs[tw["id"]] = _fallback_brief(tw)

        # Rate limit between batches
        if batch_start + BATCH_SIZE < len(tweets):
            time.sleep(1.5)

    return briefs
