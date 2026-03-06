"""Batch user info API client — fallback for missing follower counts."""

import requests

BASE_URL = "https://api.twitterapi.io"
BATCH_SIZE = 100


def batch_lookup(api_key, user_ids):
    """Lookup follower counts for a batch of user IDs.
    Returns {user_id: followers_count} dict.
    """
    result = {}
    for i in range(0, len(user_ids), BATCH_SIZE):
        chunk = user_ids[i : i + BATCH_SIZE]
        resp = requests.get(
            f"{BASE_URL}/twitter/user/batch_info_by_ids",
            params={"userIds": ",".join(chunk)},
            headers={"X-API-Key": api_key},
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        for user in data.get("users", []):
            result[user["id"]] = user.get("followers", 0)
    return result


def single_lookup(api_key, username):
    """Lookup follower count for a single username. Returns count or None."""
    try:
        resp = requests.get(
            f"{BASE_URL}/twitter/user/info",
            params={"userName": username},
            headers={"X-API-Key": api_key},
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        user = data.get("data", {})
        return user.get("followers")
    except Exception:
        return None


def fill_missing_followers(api_key, tweets):
    """Find tweets with missing/None/0 followers, batch lookup, patch in-place."""
    missing = {}  # user_id -> list of author dicts to patch
    for tweet in tweets:
        author = tweet.get("author", {})
        if not author.get("followers"):
            uid = author.get("id")
            if uid:
                missing.setdefault(uid, []).append(author)

    if not missing:
        return 0

    user_ids = list(missing.keys())
    looked_up = batch_lookup(api_key, user_ids)

    patched = 0
    for uid, authors in missing.items():
        count = looked_up.get(uid)
        if count:
            for author in authors:
                author["followers"] = count
                patched += 1

    return patched
