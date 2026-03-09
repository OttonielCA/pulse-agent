"""Fetch and expand a single tweet by URL for the /brief command."""

import re
import urllib.request
import urllib.parse
import json

TWEET_URL = "https://api.twitterapi.io/twitter/tweet"
THREAD_URL = "https://api.twitterapi.io/twitter/tweet/thread_context"
ARTICLE_URL = "https://api.twitterapi.io/twitter/article"

REQUEST_TIMEOUT = 20


def parse_tweet_url(url: str) -> str | None:
    """Extract tweet ID using re.search(r'/status/(\\d+)', url)."""
    m = re.search(r"/status/(\d+)", url)
    return m.group(1) if m else None


def fetch_tweet_by_id(api_key: str, tweet_id: str) -> dict | None:
    """GET /twitter/tweet?tweet_id={id}. Returns normalized tweet dict or None."""
    params = urllib.parse.urlencode({"tweet_id": tweet_id})
    req = urllib.request.Request(
        f"{TWEET_URL}?{params}",
        headers={"X-API-Key": api_key},
    )
    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
            if resp.status == 404:
                return None
            data = json.loads(resp.read())
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        if e.code == 429:
            raise RuntimeError("Rate limited — try again shortly")
        raise
    except Exception:
        return None

    # Handle both bare response and {"tweet": {...}} wrapper
    tweet = data.get("tweet") if isinstance(data, dict) and "tweet" in data else data

    if not tweet or not isinstance(tweet, dict):
        return None

    # Normalize required fields with safe defaults
    tweet.setdefault("id", tweet_id)
    tweet.setdefault("text", "")
    tweet.setdefault("author", {})
    tweet["author"].setdefault("userName", "unknown")
    tweet["author"].setdefault("followers", 0)
    tweet.setdefault("createdAt", "")
    tweet.setdefault("url", f"https://x.com/i/status/{tweet_id}")
    tweet.setdefault("viewCount", 0)
    tweet.setdefault("retweetCount", 0)
    tweet.setdefault("replyCount", 0)
    tweet.setdefault("bookmarkCount", 0)
    tweet.setdefault("likeCount", 0)

    return tweet


def expand_by_type(api_key: str, tweet: dict, content_type: str) -> dict:
    """Expand tweet content based on user-specified type.

    - 'thread': fetches thread_context, concatenates all text into _full_text
    - 'article': fetches article body into _full_text
    - 'tweet': passthrough, _full_text = tweet['text']
    Always sets tweet['_content_type'] = content_type.
    Falls back silently on API error.
    """
    tweet_id = tweet.get("id", "")
    tweet["_content_type"] = content_type

    if content_type == "thread":
        try:
            params = urllib.parse.urlencode({"tweetId": tweet_id})
            req = urllib.request.Request(
                f"{THREAD_URL}?{params}",
                headers={"X-API-Key": api_key},
            )
            with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
                data = json.loads(resp.read())

            parts = []
            for t in data.get("parentTweets", []):
                text = t.get("text", "").strip()
                if text:
                    parts.append(text)
            main_text = (data.get("tweet") or {}).get("text") or tweet.get("text", "")
            if main_text.strip():
                parts.append(main_text.strip())
            for t in data.get("replies", []):
                text = t.get("text", "").strip()
                if text:
                    parts.append(text)

            tweet["_full_text"] = "\n\n".join(parts) if parts else tweet.get("text", "")
        except Exception:
            tweet["_full_text"] = tweet.get("text", "")

    elif content_type == "article":
        try:
            params = urllib.parse.urlencode({"tweetId": tweet_id})
            req = urllib.request.Request(
                f"{ARTICLE_URL}?{params}",
                headers={"X-API-Key": api_key},
            )
            with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
                data = json.loads(resp.read())

            # Extract article body from response
            body = (
                data.get("body")
                or data.get("content")
                or data.get("article_content")
                or data.get("text")
                or ""
            )
            tweet["_full_text"] = body if body else tweet.get("text", "")
        except Exception:
            tweet["_full_text"] = tweet.get("text", "")

    else:
        # tweet passthrough
        tweet["_full_text"] = tweet.get("text", "")

    return tweet
