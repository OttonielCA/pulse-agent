"""Thread detection and expansion via TwitterAPI.io thread_context endpoint."""

import os
import sys
import time

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from lib.logger import get_logger

log = get_logger("pulse/scout")

THREAD_URL = "https://api.twitterapi.io/twitter/tweet/thread_context"
REQUEST_TIMEOUT = 20


def is_thread_starter(tweet):
    """Heuristic: detect if a tweet is likely a thread starter."""
    # Must not be a reply to someone else
    if tweet.get("isReply", False):
        return False

    # Must have replies (self-replies form the thread)
    if tweet.get("replyCount", 0) < 1:
        return False

    text = tweet.get("text", "")

    # Explicit thread signals
    if "\U0001f9f5" in text:  # thread emoji
        return True
    if "(1/" in text or "1/" in text[:10]:
        return True
    if text.lower().startswith("thread:") or text.lower().startswith("a thread"):
        return True

    # High reply count relative to other engagement suggests self-thread
    replies = tweet.get("replyCount", 0)
    retweets = tweet.get("retweetCount", 0)
    if replies > 3 and retweets > 0 and replies / max(retweets, 1) > 0.5:
        return True

    return False


def fetch_thread(api_key, tweet_id):
    """Fetch full thread context for a tweet. Returns dict or None."""
    headers = {"X-API-Key": api_key}
    params = {"tweetId": str(tweet_id)}

    try:
        resp = requests.get(
            THREAD_URL, headers=headers, params=params, timeout=REQUEST_TIMEOUT
        )
    except requests.exceptions.RequestException as e:
        log.error("Thread fetch failed", error=str(e), tweet_id=tweet_id)
        return None

    if resp.status_code != 200:
        log.warn("Thread fetch error", status=resp.status_code, tweet_id=tweet_id)
        return None

    try:
        data = resp.json()
    except ValueError:
        log.error("Thread invalid JSON", tweet_id=tweet_id)
        return None

    return {
        "root_tweet_id": tweet_id,
        "parent_tweets": data.get("parentTweets", []),
        "full_tweet": data.get("tweet", {}),
        "replies": data.get("replies", []),
    }


def expand_threads(api_key, tweets, max_threads=30):
    """Identify thread starters and fetch full threads. Returns list of thread dicts."""
    starters = [t for t in tweets if is_thread_starter(t)]
    log.info("Thread starters found", count=len(starters), cap=max_threads)

    threads = []
    for t in starters[:max_threads]:
        tweet_id = t.get("id")
        if not tweet_id:
            continue
        thread = fetch_thread(api_key, tweet_id)
        if thread:
            threads.append(thread)
        time.sleep(0.3)

    log.info("Threads expanded", fetched=len(threads))
    return threads
