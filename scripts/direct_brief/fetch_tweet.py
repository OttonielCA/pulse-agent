"""Fetch and expand a single tweet by URL for the /brief command."""

import re

import requests

TWEETS_URL = "https://api.twitterapi.io/twitter/tweets"
ARTICLE_URL = "https://api.twitterapi.io/twitter/article"

REQUEST_TIMEOUT = 20


def parse_tweet_url(url: str) -> str | None:
    """Extract tweet ID using re.search(r'/status/(\\d+)', url)."""
    m = re.search(r"/status/(\d+)", url)
    return m.group(1) if m else None


def fetch_tweet_by_id(api_key: str, tweet_id: str) -> dict | None:
    """GET /twitter/tweets?tweet_ids={id}. Returns normalized tweet dict or None."""
    headers = {"X-API-Key": api_key}
    params = {"tweet_ids": tweet_id}

    try:
        resp = requests.get(TWEETS_URL, headers=headers, params=params, timeout=REQUEST_TIMEOUT)
    except requests.exceptions.RequestException as e:
        raise RuntimeError(f"Network error fetching tweet: {e}")

    if resp.status_code == 404:
        return None
    if resp.status_code == 429:
        raise RuntimeError("Rate limited — try again shortly")
    if resp.status_code != 200:
        raise RuntimeError(f"API error {resp.status_code}: {resp.text[:200]}")

    try:
        data = resp.json()
    except ValueError:
        raise RuntimeError("Invalid JSON response from API")

    # Response is a list or wrapped in {"tweets": [...]}
    tweets = data if isinstance(data, list) else data.get("tweets", [])
    tweet = tweets[0] if tweets else None

    if not tweet or not isinstance(tweet, dict):
        return None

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

    - 'article': fetches full article body into _full_text
    - 'tweet': passthrough, _full_text = tweet['text']
    Always sets tweet['_content_type'] = content_type.
    Falls back silently on API error.
    """
    tweet_id = tweet.get("id", "")
    tweet["_content_type"] = content_type
    headers = {"X-API-Key": api_key}

    if content_type == "article":
        try:
            resp = requests.get(
                ARTICLE_URL, headers=headers,
                params={"tweet_id": tweet_id}, timeout=REQUEST_TIMEOUT,
            )
            if resp.status_code == 200:
                data = resp.json()
                article = data.get("article", {})
                contents = article.get("contents", [])
                body = "\n\n".join(
                    item["text"] for item in contents if item.get("text")
                )
                if body:
                    tweet["_full_text"] = body
                    # Also pull author info from article if richer
                    if article.get("author") and not tweet.get("author", {}).get("followers"):
                        tweet["author"] = article["author"]
                else:
                    tweet["_full_text"] = tweet.get("text", "")
            else:
                tweet["_full_text"] = tweet.get("text", "")
        except Exception:
            tweet["_full_text"] = tweet.get("text", "")

    else:
        tweet["_full_text"] = tweet.get("text", "")

    return tweet
