"""Core enrichment logic — validate engagement fields, compute derived metrics."""

ENGAGEMENT_FIELDS = ["viewCount", "retweetCount", "replyCount", "bookmarkCount", "likeCount"]


def validate_engagement(tweet):
    """Ensure all engagement fields exist, defaulting missing ones to 0."""
    for field in ENGAGEMENT_FIELDS:
        if tweet.get(field) is None:
            tweet[field] = 0


def compute_derived_metrics(tweet):
    """Add _followers, _viral_ratio, _retweet_ratio, _engagement_score to tweet."""
    followers = 0
    author = tweet.get("author")
    if author and author.get("followers"):
        followers = author["followers"]

    tweet["_followers"] = followers

    if followers > 0:
        tweet["_viral_ratio"] = round(tweet["viewCount"] / followers, 4)
        tweet["_retweet_ratio"] = round(tweet["retweetCount"] / followers, 4)
    else:
        tweet["_viral_ratio"] = 0
        tweet["_retweet_ratio"] = 0

    tweet["_engagement_score"] = (
        tweet["retweetCount"] * 20
        + tweet["replyCount"] * 13.5
        + tweet["bookmarkCount"] * 10
        + tweet["likeCount"] * 1
    )


def enrich_tweet(tweet):
    """Run validation and compute derived metrics. Returns the tweet."""
    validate_engagement(tweet)
    compute_derived_metrics(tweet)
    return tweet
