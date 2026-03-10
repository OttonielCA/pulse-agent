"""Message compilation for Discord notifications.

Formats pipeline summaries, heartbeat alerts, etc. into ready-to-send
messages. Does NOT send to Discord — Pulse handles delivery.
"""

from datetime import date


def week_info() -> tuple[int, str]:
    """Return (week_number, iso_date) for today."""
    today = date.today()
    return today.isocalendar().week, today.isoformat()


def compile_summary(stats: dict, brief_count: int) -> str:
    """Format the pipeline completion summary message."""
    week, iso_date = week_info()
    tweets = stats.get("tweets", [])
    week_folder = f"week-{week}_{iso_date}"

    # Top 5 by composite score
    top5 = sorted(tweets, key=lambda t: t.get("_composite_score", 0), reverse=True)[:5]
    top_lines = []
    for i, tw in enumerate(top5, 1):
        score = tw.get("_composite_score", 0)
        author = tw.get("author", {}).get("userName", "?")
        niche = tw.get("_niche", "?")
        title = (tw.get("text") or "").split("\n")[0][:60]
        top_lines.append(f"  {i}. {score:.0f} — @{author}: {title} ({niche})")

    top_section = "\n".join(top_lines) if top_lines else "  (none)"

    return (
        f"**Pulse Weekly Run Complete — Week {week} ({iso_date})**\n\n"
        f"Pipeline Summary:\n"
        f"  - Raw content pulled: {stats['raw_count']}\n"
        f"  - Passed Phase 1 (metrics): {stats['phase1_count']}\n"
        f"  - Passed Phase 2 (score >= {stats['threshold']}): {stats['above_threshold']}\n"
        f"  - Briefs generated: {brief_count}\n\n"
        f"Top 5 Briefs:\n{top_section}\n\n"
        f"Saved to: pulse-briefs/{week_folder}/"
    )


def compile_heartbeat_fail() -> str:
    """Format a heartbeat failure alert."""
    week, _ = week_info()
    return f"**Pulse heartbeat failed** — pipeline did not start for Week {week}"


def compile_test() -> str:
    """Format a test/ping message."""
    week, iso_date = week_info()
    return f"Pulse reporter test — Week {week} ({iso_date}) — bot + channel OK"
