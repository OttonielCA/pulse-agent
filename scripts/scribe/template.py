"""Markdown rendering, filename generation, and helpers for scribe briefs."""

import re
from datetime import date, datetime

NICHE_MAP = {
    "AI": "ai-tech",
    "Crypto": "crypto",
}


def map_niche(raw: str) -> str:
    """Map raw niche label to normalized slug."""
    return NICHE_MAP.get(raw, raw.lower())


def parse_twitter_date(date_str: str) -> str:
    """Parse Twitter date format to YYYY-MM-DD. Falls back to today on error."""
    try:
        dt = datetime.strptime(date_str, "%a %b %d %H:%M:%S %z %Y")
        return dt.strftime("%Y-%m-%d")
    except (ValueError, TypeError):
        return date.today().isoformat()


def _slugify(text: str) -> str:
    """Convert text to lowercase hyphenated words, letters/digits only."""
    text = re.sub(r"[^a-z0-9\s-]", "", text.lower())
    words = text.split()
    return "-".join(words) if words else "topic"


def make_filename(score: float, slug: str) -> str:
    """Build filename: {int(score)}_{three-word-slug}.md"""
    slug = _sanitize_slug(slug)
    return f"{int(score)}_{slug}.md"


def _sanitize_slug(slug: str) -> str:
    """Enforce exactly 3 hyphenated lowercase words."""
    # Insert hyphens at camelCase boundaries before lowercasing
    slug = re.sub(r"([a-z])([A-Z])", r"\1-\2", slug)
    clean = re.sub(r"[^a-z0-9-]", "", slug.lower())
    words = [w for w in clean.split("-") if w]
    if len(words) > 3:
        words = words[:3]
    while len(words) < 3:
        words.append("topic")
    return "-".join(words)


def render_brief(tweet: dict, brief: dict) -> str:
    """Render a complete markdown brief with YAML frontmatter."""
    author = tweet.get("author", {}).get("userName", "unknown")
    url = tweet.get("url", "")
    niche = map_niche(tweet.get("_niche", ""))
    style = tweet.get("_style", "")
    score = int(tweet.get("_composite_score", 0))
    date_found = parse_twitter_date(tweet.get("createdAt", ""))

    # Engagement stats
    eng = {
        "views": tweet.get("viewCount", 0),
        "retweets": tweet.get("retweetCount", 0),
        "replies": tweet.get("replyCount", 0),
        "bookmarks": tweet.get("bookmarkCount", 0),
        "likes": tweet.get("likeCount", 0),
        "viral_ratio": tweet.get("_viral_ratio", 0),
    }

    trend_terms = brief.get("trend_terms", [])
    trend_str = ", ".join(trend_terms) if trend_terms else ""

    # Key points as bullet list
    key_points = brief.get("key_points", [])
    bullets = "\n".join(f"- {pt}" for pt in key_points) if key_points else "- N/A"

    text = tweet.get("_full_text") or tweet.get("text", "")

    return f"""---
score: {score}
source_url: {url}
author: "@{author}"
date_found: {date_found}
niche: {niche}
content_style: {style}
trend_terms: [{trend_str}]
engagement:
  views: {eng['views']}
  retweets: {eng['retweets']}
  replies: {eng['replies']}
  bookmarks: {eng['bookmarks']}
  likes: {eng['likes']}
  viral_ratio: {eng['viral_ratio']}
---

# {brief.get('title', 'Untitled')}

## Hook
{brief.get('hook', '')}

## Summary
{brief.get('summary', '')}

## Key Points
{bullets}

## Script Angle
{brief.get('script_angle', '')}

## Source Text
{text}
"""
