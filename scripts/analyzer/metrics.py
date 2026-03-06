"""Compute additional engagement metrics and composite virality score."""


def compute_metrics(tweet: dict) -> dict:
    """Add derived metrics to a tweet dict. Mutates and returns the tweet."""
    views = tweet.get("viewCount", 0) or 0
    retweets = tweet.get("retweetCount", 0) or 0
    replies = tweet.get("replyCount", 0) or 0
    likes = tweet.get("likeCount", 0) or 0
    quotes = tweet.get("quoteCount", 0) or 0
    bookmarks = tweet.get("bookmarkCount", 0) or 0
    followers = tweet.get("_followers", 0) or 0

    total_eng = retweets + replies + likes + quotes + bookmarks

    tweet["_engagement_rate"] = round(total_eng / max(views, 1), 6)
    tweet["_discussion_ratio"] = round((replies + quotes) / max(retweets, 1), 6)
    tweet["_total_eng_ratio"] = round(total_eng / max(followers, 1), 6)
    tweet["_virality_score"] = _virality_score(tweet, views, total_eng, followers)

    return tweet


def _virality_score(tweet: dict, views: int, total_eng: int, followers: int) -> float:
    """Compute composite virality score (0-100)."""
    viral_ratio = tweet.get("_viral_ratio", 0) or 0
    engagement_rate = tweet.get("_engagement_rate", 0)
    engagement_score = tweet.get("_engagement_score", 0) or 0
    discussion_ratio = tweet.get("_discussion_ratio", 0)

    score = (
        min(views / 100_000, 1) * 20           # Views magnitude
        + min(viral_ratio / 20, 1) * 25         # Viral ratio
        + min(engagement_rate / 0.05, 1) * 25   # Engagement rate
        + min(engagement_score / 30_000, 1) * 15 # Engagement score
        + min(discussion_ratio / 0.50, 1) * 15   # Discussion ratio
    )

    return round(max(0, min(score, 100)), 2)
