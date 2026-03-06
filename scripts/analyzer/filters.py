"""Hard binary filters for tweet qualification."""

MIN_VIEWS = 10_000
MIN_TEXT_LENGTH = 50


def apply_hard_filters(tweet: dict) -> tuple[bool, str | None]:
    """Return (passed, rejection_reason). reason is None if passed."""
    views = tweet.get("viewCount", 0) or 0
    if views < MIN_VIEWS:
        return False, "low_views"

    text = (tweet.get("text") or "").strip()
    if len(text) < MIN_TEXT_LENGTH:
        return False, "short_text"

    if tweet.get("retweeted_tweet"):
        return False, "is_retweet"

    if tweet.get("lang", "en") != "en":
        return False, "non_english"

    return True, None
