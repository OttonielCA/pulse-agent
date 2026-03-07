"""Engagement percentile, format match lookup, and composite score calculation."""

# Format match scores by _style
FORMAT_MATCH_SCORES = {
    "educational_thread": 95,
    "alpha_drop": 90,
    "trade_recap": 85,
    "founder_takes": 85,
    "news_breaking": 80,
    "insider_smart_money": 80,
    "comparison_versus": 75,
    "pnl_flex": 70,
    "top_rankings": 70,
    "fomo_hype": 50,
}

# Style name mappings from actual data → canonical names
STYLE_ALIASES = {
    "comparison": "comparison_versus",
    "insider": "insider_smart_money",
}

DEFAULT_FORMAT_SCORE = 40


def percentile_rank(values: list[float], value: float) -> float:
    """Compute percentile rank (0-100) of value within values."""
    if not values:
        return 0.0
    count_below = sum(1 for v in values if v <= value)
    return round(count_below / len(values) * 100, 2)


def compute_engagement_percentiles(tweets: list[dict]) -> dict[str, float]:
    """Compute engagement percentile for each tweet. Returns {tweet_id: percentile}."""
    all_scores = [tw.get("_engagement_score", 0) for tw in tweets]
    return {
        tw["id"]: percentile_rank(all_scores, tw.get("_engagement_score", 0))
        for tw in tweets
    }


def get_format_match_score(style: str) -> int:
    """Look up format match score for a style, handling aliases."""
    canonical = STYLE_ALIASES.get(style, style)
    return FORMAT_MATCH_SCORES.get(canonical, DEFAULT_FORMAT_SCORE)


def compute_format_match_scores(tweets: list[dict]) -> dict[str, int]:
    """Compute format match score for each tweet. Returns {tweet_id: score}."""
    return {
        tw["id"]: get_format_match_score(tw.get("_style", ""))
        for tw in tweets
    }


def composite_score(
    narrative: float,
    info_density: float,
    engagement_percentile: float,
    format_match: float,
    originality: float,
) -> float:
    """Compute weighted composite score (0-100).

    Weights: narrative 30%, info_density 25%, engagement 20%, format_match 15%, originality 10%
    """
    return round(
        narrative * 0.30
        + info_density * 0.25
        + engagement_percentile * 0.20
        + format_match * 0.15
        + originality * 0.10,
        2,
    )
