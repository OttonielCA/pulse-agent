"""pytrends wrapper with LLM-assisted keyword extraction and graceful failures.

All pytrends failures default to score 50 (neutral).
"""

import json
import math
import re
import signal
import time
import urllib.request

MODEL = "x-ai/grok-4.1-fast"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
KEYWORD_BATCH_SIZE = 10
DEFAULT_SCORE = 50


def extract_keywords_heuristic(tweet: dict) -> list[str]:
    """Extract keywords from hashtags, cashtags, and capitalized phrases."""
    text = tweet.get("text") or ""
    keywords = []

    # Hashtags (without #)
    for m in re.finditer(r"#(\w{2,30})", text):
        keywords.append(m.group(1))

    # Cashtags (without $)
    for m in re.finditer(r"\$([A-Z]{2,10})\b", text):
        keywords.append(m.group(1))

    # Capitalized multi-word phrases (2-4 words, likely proper nouns/topics)
    for m in re.finditer(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})\b", text):
        keywords.append(m.group(1))

    # Deduplicate, keep order
    seen = set()
    result = []
    for kw in keywords:
        low = kw.lower()
        if low not in seen:
            seen.add(low)
            result.append(kw)
    return result[:5]


def extract_keywords_llm(
    tweets: list[dict], api_key: str
) -> dict[str, list[str]]:
    """Batch LLM keyword extraction. Returns {tweet_id: [keywords]}."""
    all_keywords: dict[str, list[str]] = {}

    total_batches = math.ceil(len(tweets) / KEYWORD_BATCH_SIZE)
    for batch_start in range(0, len(tweets), KEYWORD_BATCH_SIZE):
        batch_num = batch_start // KEYWORD_BATCH_SIZE + 1
        print(f"[trends] Keyword batch {batch_num}/{total_batches}...", flush=True)
        batch = tweets[batch_start : batch_start + KEYWORD_BATCH_SIZE]

        lines = []
        for i, tw in enumerate(batch, 1):
            text = (tw.get("text") or "")[:300]
            lines.append(f"[{i}] {text}")
        batch_text = "\n".join(lines)

        prompt = (
            "For each tweet, extract 1-3 Google Trends search keywords that "
            "best capture the topic someone would search for. Focus on trending "
            "topics, not generic words.\n\n"
            f"{batch_text}\n\n"
            'Respond ONLY with JSON: [{"idx": 1, "keywords": ["keyword1", "keyword2"]}, ...]'
        )

        try:
            payload = json.dumps({
                "model": MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.2,
                "max_tokens": 1500,
            }).encode()

            req = urllib.request.Request(
                OPENROUTER_URL,
                data=payload,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {api_key}",
                },
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                result = json.loads(resp.read())

            content = result["choices"][0]["message"]["content"].strip()
            # Strip markdown fences
            m = re.search(r"```(?:json)?\s*(.*?)```", content, re.DOTALL)
            if m:
                content = m.group(1).strip()

            parsed = json.loads(content)
            if isinstance(parsed, list):
                for item in parsed:
                    idx = item.get("idx", 0) - 1
                    if 0 <= idx < len(batch):
                        kws = item.get("keywords", [])
                        if isinstance(kws, list):
                            all_keywords[batch[idx]["id"]] = [
                                str(k) for k in kws[:3]
                            ]
        except Exception:
            # On failure, skip this batch — heuristic fallback will cover
            pass

        if batch_start + KEYWORD_BATCH_SIZE < len(tweets):
            time.sleep(1)

    return all_keywords


def extract_keywords(
    tweets: list[dict], api_key: str
) -> dict[str, list[str]]:
    """Combine heuristic + LLM keyword extraction. LLM takes priority."""
    # Heuristic baseline for all tweets
    heuristic = {tw["id"]: extract_keywords_heuristic(tw) for tw in tweets}

    # LLM extraction
    llm_keywords = extract_keywords_llm(tweets, api_key)

    # Merge: LLM priority, fill gaps with heuristic
    merged: dict[str, list[str]] = {}
    for tw in tweets:
        tid = tw["id"]
        if tid in llm_keywords and llm_keywords[tid]:
            merged[tid] = llm_keywords[tid]
        elif tid in heuristic and heuristic[tid]:
            merged[tid] = heuristic[tid]
        else:
            merged[tid] = []
    return merged


class _Timeout(Exception):
    pass


def _alarm_handler(signum, frame):
    raise _Timeout()


PYTRENDS_TIMEOUT = 15  # seconds per group


def lookup_trends(
    keywords: list[str], timeframe: str = "now 7-d"
) -> dict[str, float]:
    """Lookup Google Trends interest for keywords. Returns {keyword: 0-100 score}.

    Cached: duplicate keywords share one lookup.
    On failure, returns DEFAULT_SCORE for all keywords.
    """
    try:
        from pytrends.request import TrendReq
    except ImportError:
        return {kw: DEFAULT_SCORE for kw in keywords}

    cache: dict[str, float] = {}
    unique = list(dict.fromkeys(keywords))  # dedupe, preserve order
    total_groups = math.ceil(len(unique) / 5)

    # Process in groups of 5 (pytrends limit)
    for i in range(0, len(unique), 5):
        group = unique[i : i + 5]
        group_num = i // 5 + 1
        print(f"[trends] Trends group {group_num}/{total_groups} ({timeframe})...", flush=True)
        success = False
        for attempt in range(3):
            try:
                old_handler = signal.signal(signal.SIGALRM, _alarm_handler)
                signal.alarm(PYTRENDS_TIMEOUT)
                try:
                    pytrends = TrendReq(hl="en-US", tz=300)
                    pytrends.build_payload(group, timeframe=timeframe)
                    df = pytrends.interest_over_time()
                finally:
                    signal.alarm(0)
                    signal.signal(signal.SIGALRM, old_handler)
                if df is not None and not df.empty:
                    for kw in group:
                        if kw in df.columns:
                            cache[kw] = float(df[kw].max())
                        else:
                            cache[kw] = DEFAULT_SCORE
                else:
                    for kw in group:
                        cache[kw] = DEFAULT_SCORE
                success = True
                break
            except _Timeout:
                print(f"[trends] Group {group_num} timed out (attempt {attempt + 1}/3)", flush=True)
                time.sleep(2)
            except Exception:
                time.sleep(min(2 ** (attempt + 1), 8))  # 2, 4, 8 cap

        if not success:
            for kw in group:
                cache[kw] = DEFAULT_SCORE

        # Rate limit between groups
        if i + 5 < len(unique):
            time.sleep(2)

    return cache


def score_trend_relevance(
    tweet_keywords: list[str],
    cache_7d: dict[str, float],
    cache_30d: dict[str, float],
) -> float:
    """Compute 0-100 trend score for a tweet using blended 7d/30d data."""
    if not tweet_keywords:
        return DEFAULT_SCORE

    scores_7d = [cache_7d.get(kw, DEFAULT_SCORE) for kw in tweet_keywords]
    scores_30d = [cache_30d.get(kw, DEFAULT_SCORE) for kw in tweet_keywords]

    max_7d = max(scores_7d) if scores_7d else DEFAULT_SCORE
    max_30d = max(scores_30d) if scores_30d else DEFAULT_SCORE

    return round(0.7 * max_7d + 0.3 * max_30d, 2)


def run_trend_scoring(
    tweets: list[dict], api_key: str
) -> tuple[dict[str, float], int, int]:
    """Full trend scoring pipeline. Returns (tweet_id→score, succeeded, failed)."""
    # Extract keywords
    print(f"[trends] Phase 1: extracting keywords from {len(tweets)} tweets...", flush=True)
    keywords_map = extract_keywords(tweets, api_key)

    # Collect all unique keywords
    all_keywords = []
    for kws in keywords_map.values():
        all_keywords.extend(kws)
    unique_keywords = list(dict.fromkeys(all_keywords))
    print(f"[trends] {len(unique_keywords)} unique keywords extracted", flush=True)

    # Lookup trends
    print("[trends] Phase 2: looking up 7-day trends...", flush=True)
    cache_7d = lookup_trends(unique_keywords, "now 7-d")
    print("[trends] Phase 3: looking up 30-day trends...", flush=True)
    cache_30d = lookup_trends(unique_keywords, "today 1-m")

    # Count successes/failures
    succeeded = sum(1 for v in cache_7d.values() if v != DEFAULT_SCORE)
    failed = sum(1 for v in cache_7d.values() if v == DEFAULT_SCORE)

    # Score each tweet
    scores: dict[str, float] = {}
    for tw in tweets:
        tid = tw["id"]
        kws = keywords_map.get(tid, [])
        scores[tid] = score_trend_relevance(kws, cache_7d, cache_30d)

    return scores, succeeded, failed
