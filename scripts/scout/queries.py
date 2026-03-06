"""Preconfigured search queries for Scout — 2 niches × 10 content styles."""

from datetime import date, timedelta

SINCE_DATE = date.today() - timedelta(days=7)
_since = SINCE_DATE.isoformat()

STYLES = [
    "educational_thread",
    "pnl_flex",
    "alpha_drop",
    "trade_recap",
    "fomo_hype",
    "news_breaking",
    "top_rankings",
    "comparison",
    "founder_takes",
    "insider",
]

QUERIES = [
    # ── AI/Tech niche ──────────────────────────────────────────────
    {
        "id": "ai_educational_thread",
        "niche": "AI",
        "style": "educational_thread",
        "query": f'("how I" OR "how to" OR "step by step" OR "guide to") (AI OR "machine learning" OR LLM OR "language model") min_faves:100 min_retweets:10 lang:en -filter:replies since:{_since}',
        "max_pages": 6,
    },
    {
        "id": "ai_pnl_flex",
        "niche": "AI",
        "style": "pnl_flex",
        "query": f'("I made" OR "I earned" OR "turned" OR "my strategy") (AI OR "AI tool" OR automation OR "no-code") min_faves:100 min_retweets:10 lang:en -filter:replies since:{_since}',
        "max_pages": 5,
    },
    {
        "id": "ai_alpha_drop",
        "niche": "AI",
        "style": "alpha_drop",
        "query": f'("no one is talking about" OR "under the radar" OR "hidden gem" OR DYOR) (AI OR LLM OR "AI tool") min_faves:100 min_retweets:10 lang:en -filter:replies since:{_since}',
        "max_pages": 5,
    },
    {
        "id": "ai_trade_recap",
        "niche": "AI",
        "style": "trade_recap",
        "query": f'("here\'s how I use" OR "breakdown:" OR "exact prompt" OR "my workflow") AI min_faves:50 min_retweets:5 lang:en -filter:replies since:{_since}',
        "max_pages": 5,
    },
    {
        "id": "ai_fomo_hype",
        "niche": "AI",
        "style": "fomo_hype",
        "query": f'("don\'t sleep on" OR "don\'t fade" OR "just getting started" OR "game changer") AI min_faves:100 min_retweets:10 lang:en -filter:replies since:{_since}',
        "max_pages": 5,
    },
    {
        "id": "ai_news_breaking",
        "niche": "AI",
        "style": "news_breaking",
        "query": f'("BREAKING" OR "just announced" OR "just dropped" OR "just released") (AI OR OpenAI OR Anthropic OR Google OR Meta) min_faves:50 min_retweets:15 lang:en -filter:replies since:{_since}',
        "max_pages": 6,
    },
    {
        "id": "ai_top_rankings",
        "niche": "AI",
        "style": "top_rankings",
        "query": f'("top 5" OR "top 10" OR "best AI" OR "must-use") (AI OR tools OR "AI tools") min_faves:100 min_retweets:10 lang:en -filter:replies since:{_since}',
        "max_pages": 5,
    },
    {
        "id": "ai_comparison",
        "niche": "AI",
        "style": "comparison",
        "query": f'("vs" OR "versus" OR "compared to" OR "why I switched") (GPT OR Claude OR Gemini OR Llama OR "AI model") min_faves:100 min_retweets:10 lang:en -filter:replies since:{_since}',
        "max_pages": 5,
    },
    {
        "id": "ai_founder_takes",
        "niche": "AI",
        "style": "founder_takes",
        "query": f'("unpopular opinion" OR "hot take" OR "my take" OR "controversial") AI min_faves:50 min_retweets:5 lang:en -filter:replies since:{_since}',
        "max_pages": 5,
    },
    {
        "id": "ai_insider",
        "niche": "AI",
        "style": "insider",
        "query": f'("insiders" OR "early adopters" OR "before everyone else" OR "alpha") (AI OR "AI company") min_faves:100 min_retweets:10 lang:en -filter:replies since:{_since}',
        "max_pages": 5,
    },
    # ── Crypto niche ───────────────────────────────────────────────
    {
        "id": "crypto_educational_thread",
        "niche": "Crypto",
        "style": "educational_thread",
        "query": f'("how I" OR "how to" OR "step by step" OR "guide to") (crypto OR bitcoin OR ethereum OR DeFi OR web3) min_faves:100 min_retweets:10 lang:en -filter:replies since:{_since}',
        "max_pages": 6,
    },
    {
        "id": "crypto_pnl_flex",
        "niche": "Crypto",
        "style": "pnl_flex",
        "query": f'("I made" OR "turned" OR "profit" OR "gains") (crypto OR bitcoin OR ETH OR altcoin OR "on-chain") min_faves:100 min_retweets:15 lang:en -filter:replies since:{_since}',
        "max_pages": 6,
    },
    {
        "id": "crypto_alpha_drop",
        "niche": "Crypto",
        "style": "alpha_drop",
        "query": f'("no one is talking about" OR "under the radar" OR "hidden gem" OR "alpha") (crypto OR DeFi OR altcoin OR token) min_faves:100 min_retweets:15 lang:en -filter:replies since:{_since}',
        "max_pages": 5,
    },
    {
        "id": "crypto_trade_recap",
        "niche": "Crypto",
        "style": "trade_recap",
        "query": f'("exact trade" OR "breakdown" OR "trade recap" OR "entry" OR "exit") (crypto OR bitcoin OR ETH) min_faves:50 min_retweets:10 lang:en -filter:replies since:{_since}',
        "max_pages": 5,
    },
    {
        "id": "crypto_fomo_hype",
        "niche": "Crypto",
        "style": "fomo_hype",
        "query": f'("don\'t fade" OR "just getting started" OR "next 100x" OR "you\'re early") (crypto OR bitcoin OR altcoin) min_faves:100 min_retweets:15 lang:en -filter:replies since:{_since}',
        "max_pages": 5,
    },
    {
        "id": "crypto_news_breaking",
        "niche": "Crypto",
        "style": "news_breaking",
        "query": f'("BREAKING" OR "just announced" OR "just in") (bitcoin OR ethereum OR crypto OR SEC OR ETF) min_faves:50 min_retweets:20 lang:en -filter:replies since:{_since}',
        "max_pages": 6,
    },
    {
        "id": "crypto_top_rankings",
        "niche": "Crypto",
        "style": "top_rankings",
        "query": f'("top 5" OR "top 10" OR "best crypto" OR "must watch") (altcoin OR DeFi OR crypto OR token) min_faves:100 min_retweets:10 lang:en -filter:replies since:{_since}',
        "max_pages": 5,
    },
    {
        "id": "crypto_comparison",
        "niche": "Crypto",
        "style": "comparison",
        "query": f'("vs" OR "versus" OR "compared to" OR "why I switched") (bitcoin OR ethereum OR solana OR "layer 2" OR altcoin) min_faves:100 min_retweets:10 lang:en -filter:replies since:{_since}',
        "max_pages": 5,
    },
    {
        "id": "crypto_founder_takes",
        "niche": "Crypto",
        "style": "founder_takes",
        "query": f'("unpopular opinion" OR "hot take" OR "my take") (crypto OR bitcoin OR DeFi) min_faves:50 min_retweets:5 lang:en -filter:replies since:{_since}',
        "max_pages": 5,
    },
    {
        "id": "crypto_insider",
        "niche": "Crypto",
        "style": "insider",
        "query": f'("whales are" OR "smart money" OR "accumulating" OR "on-chain data") (crypto OR bitcoin OR ETH) min_faves:100 min_retweets:15 lang:en -filter:replies since:{_since}',
        "max_pages": 5,
    },
]
