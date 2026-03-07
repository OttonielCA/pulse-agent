"""TwitterAPI.io advanced_search client with pagination and error handling."""

import os
import sys
import time

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from lib.logger import get_logger

log = get_logger("pulse/scout")

BASE_URL = "https://api.twitterapi.io/twitter/tweet/advanced_search"
PAGE_DELAY = 0.5  # seconds between paginated requests
REQUEST_TIMEOUT = 20


def fetch_page(api_key, query, query_type="Top", cursor=""):
    """Single page fetch. Returns (tweets, next_cursor, has_next)."""
    params = {"query": query, "queryType": query_type, "cursor": cursor}
    headers = {"X-API-Key": api_key}

    try:
        resp = requests.get(
            BASE_URL, headers=headers, params=params, timeout=REQUEST_TIMEOUT
        )
    except requests.exceptions.Timeout:
        log.warn("Request timeout", query=query[:80])
        return [], "", False
    except requests.exceptions.RequestException as e:
        log.error("Request failed", error=str(e), query=query[:80])
        return [], "", False

    # Rate limit — retry once after 10s
    if resp.status_code == 429:
        log.warn("Rate limited, retrying in 10s", query=query[:80])
        time.sleep(10)
        try:
            resp = requests.get(
                BASE_URL, headers=headers, params=params, timeout=REQUEST_TIMEOUT
            )
        except requests.exceptions.RequestException:
            return [], "", False
        if resp.status_code == 429:
            log.error("Rate limited twice", query=query[:80])
            return [], "", False

    # Server error — retry once after 5s
    if resp.status_code >= 500:
        log.warn("Server error, retrying in 5s", status=resp.status_code)
        time.sleep(5)
        try:
            resp = requests.get(
                BASE_URL, headers=headers, params=params, timeout=REQUEST_TIMEOUT
            )
        except requests.exceptions.RequestException:
            return [], "", False
        if resp.status_code >= 500:
            log.error("Server error persisted", status=resp.status_code)
            return [], "", False

    # Client error (bad query, etc.)
    if resp.status_code >= 400:
        log.error(
            "Client error",
            status=resp.status_code,
            body=resp.text[:200],
            query=query[:80],
        )
        return [], "", False

    try:
        data = resp.json()
    except ValueError:
        log.error("Invalid JSON response", body=resp.text[:200])
        return [], "", False

    tweets = data.get("tweets", [])
    next_cursor = data.get("next_cursor", "")
    has_next = data.get("has_next_page", False)

    return tweets, next_cursor, has_next


def search(api_key, query_dict):
    """Run a full paginated search for a query dict. Returns list of tweets."""
    query = query_dict["query"]
    max_pages = query_dict.get("max_pages", 3)
    results = []
    cursor = ""

    for page in range(max_pages):
        tweets, cursor, has_next = fetch_page(api_key, query, cursor=cursor)

        for t in tweets:
            t["_query_id"] = query_dict["id"]
            t["_niche"] = query_dict["niche"]
            t["_style"] = query_dict["style"]

        results.extend(tweets)

        if not has_next or not cursor:
            break
        if page < max_pages - 1:
            time.sleep(PAGE_DELAY)

    return results
