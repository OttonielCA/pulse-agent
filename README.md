# Pulse Pipeline

Content discovery and curation pipeline for short-form video scripts.

## Pipeline Phases

1. **Scout** - Twitter search across AI and Crypto niches (20 queries)
2. **Enricher** - Validate engagement data, fill missing follower counts
3. **Analyzer** - Hard filters + virality scoring + LLM quality gate
4. **Scorer** - Trend scoring (pytrends) + LLM scriptability scoring + composite score
5. **Scribe** - Generate markdown briefs via LLM for video production
6. **Git Agent** - Commit and push briefs to vault repo
7. **Reporter** - Compile Discord summary of pipeline results

## Setup

```bash
cp .env.example .env   # Fill in API keys
pip install -r requirements.txt
```

## Required Environment Variables

- `OPENROUTER_API_KEY_PULSE` - OpenRouter API key
- `TWITTERAPI_KEY` - TwitterAPI.io key
- `DISCORD_BOT_TOKEN` - Discord bot token
- `DISCORD_CHANNEL_ID` - Discord channel for reports
