"""Article detection and fetching via TwitterAPI.io article endpoint."""

import os
import sys
import time

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from lib.logger import get_logger

log = get_logger("pulse/scout")

ARTICLE_URL = "https://api.twitterapi.io/twitter/article"
REQUEST_TIMEOUT = 20


def is_article_tweet(tweet):
    """Heuristic: detect if a tweet likely contains an X Article (long-form)."""
    text = tweet.get("text", "")

    # Check for article card in entities/extendedEntities
    entities = tweet.get("entities", {})

    # URLs with expanded_url pointing to twitter article
    urls = entities.get("urls", [])
    for u in urls:
        expanded = u.get("expanded_url", "") or u.get("expandedUrl", "")
        if "/i/article/" in expanded or "/articles/" in expanded:
            return True

    # Short text with a link often indicates article card
    if len(text) < 100 and "t.co/" in text:
        # Check if it has high engagement (articles tend to get lots of engagement)
        views = tweet.get("viewCount", 0) or 0
        likes = tweet.get("likeCount", 0) or 0
        if views > 10000 and likes > 50:
            return True

    # Check for "article" type in tweet metadata if available
    if tweet.get("type") == "article":
        return True

    return False


def fetch_article(api_key, tweet_id):
    """Fetch full article content for a tweet. Returns dict or None."""
    headers = {"X-API-Key": api_key}
    params = {"tweetId": str(tweet_id)}

    try:
        resp = requests.get(
            ARTICLE_URL, headers=headers, params=params, timeout=REQUEST_TIMEOUT
        )
    except requests.exceptions.RequestException as e:
        log.error("Article fetch failed", error=str(e), tweet_id=tweet_id)
        return None

    if resp.status_code != 200:
        # Not all tweets have articles — 404 is expected for non-article tweets
        if resp.status_code != 404:
            log.warn(
                "Article fetch error", status=resp.status_code, tweet_id=tweet_id
            )
        return None

    try:
        data = resp.json()
    except ValueError:
        log.error("Article invalid JSON", tweet_id=tweet_id)
        return None

    return {
        "tweet_id": tweet_id,
        "article_content": data,
    }


def expand_articles(api_key, tweets, max_articles=20):
    """Identify article tweets and fetch full content. Returns list of article dicts."""
    candidates = [t for t in tweets if is_article_tweet(t)]
    log.info("Article candidates found", count=len(candidates), cap=max_articles)

    articles = []
    for t in candidates[:max_articles]:
        tweet_id = t.get("id")
        if not tweet_id:
            continue
        article = fetch_article(api_key, tweet_id)
        if article:
            articles.append(article)
        time.sleep(0.3)

    log.info("Articles fetched", count=len(articles))
    return articles
