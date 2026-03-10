# Pulse Agent

**Pulse** is an automated content discovery and curation pipeline that finds trending topics in AI and Crypto, scores them for short-form video potential, writes production-ready briefs, and delivers a weekly report to your Discord channel — entirely on autopilot.

---

## How It Works

Pulse runs as a sequence of eight pipeline phases, each building on the previous one's output:

```
Scout → Enricher → Analyzer → Expander → Scorer → Scribe → Git Agent → Reporter
```

| Phase | What it does |
|---|---|
| **Scout** | Searches Twitter/X across 20 AI and Crypto queries. Collects raw posts and threads. |
| **Enricher** | Validates engagement numbers. Fills in missing follower counts via API. |
| **Analyzer** | Applies hard filters (min engagement, recency) + an LLM quality gate to cut noise. |
| **Expander** | Expands and enriches the surviving content with additional context. |
| **Scorer** | Scores each item using Google Trends data (pytrends) + LLM scriptability scoring. Computes a composite rank. |
| **Scribe** | Generates polished markdown briefs for each top item, ready for video production. |
| **Git Agent** | Commits and pushes the generated briefs to a vault repository. |
| **Reporter** | Compiles a summary and posts it to your Discord channel. |

The pipeline is scheduled to run **every Sunday at 7:00 AM ET** via the Discord bot's built-in scheduler. You can also trigger it on demand from Discord with a slash command.

---

## Project Structure

```
pulse-agent/
├── pulse.py              # Main orchestrator — runs all phases sequentially
├── bot.py                # Discord bot with slash commands and scheduler
├── config.py             # Config loader (reads .env, validates required vars)
├── logger.py             # Structured JSON logger
├── pulse-bot.service     # systemd service file for Linux deployment
├── requirements.txt
├── .env.example
└── scripts/
    ├── scout/            # Twitter search and thread collection
    ├── enricher/         # Engagement data validation and enrichment
    ├── analyzer/         # Filters, virality scoring, LLM quality gate
    ├── expander/         # Content expansion phase
    ├── scorer/           # Trend scoring and scriptability scoring
    ├── scribe/           # LLM brief generation
    ├── git_agent/        # Vault commit and push
    └── reporter/         # Discord summary report
```

Intermediate data and generated briefs are written to `workspace/` (git-ignored). Logs go to `logs/` (also git-ignored).

---

## Setup

### 1. Clone the repo

```bash
git clone https://github.com/OttonielCA/pulse-agent.git
cd pulse-agent
```

### 2. Create a virtual environment and install dependencies

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Configure your environment

```bash
cp .env.example .env
```

Open `.env` and fill in your keys:

```env
OPENROUTER_API_KEY_PULSE="your-openrouter-key-here"
TWITTERAPI_KEY="your-twitterapi-io-key-here"
DISCORD_BOT_TOKEN="your-discord-bot-token-here"
DISCORD_CHANNEL_ID="your-discord-channel-id-here"
NOVA_QUEUE_REPO_URL="https://github.com/your-username/git-agents-sync.git"
```

| Variable | Where to get it |
|---|---|
| `OPENROUTER_API_KEY_PULSE` | [openrouter.ai](https://openrouter.ai) — used for LLM scoring and brief generation |
| `TWITTERAPI_KEY` | [twitterapi.io](https://twitterapi.io) — used for Twitter/X search |
| `DISCORD_BOT_TOKEN` | [Discord Developer Portal](https://discord.com/developers/applications) |
| `DISCORD_CHANNEL_ID` | Right-click a Discord channel → Copy Channel ID (enable Developer Mode first) |
| `NOVA_QUEUE_REPO_URL` | URL of your `git-agents-sync` GitHub repo — briefs are committed and pushed here |

---

## Running the Pipeline

### Full pipeline run

```bash
python pulse.py
```

### Run a single phase (useful for testing or re-running)

```bash
python pulse.py --phase scout
python pulse.py --phase scorer
python pulse.py --phase scribe
```

Valid phase names: `scout`, `enricher`, `analyzer`, `expander`, `scorer`, `scribe`, `git_agent`, `reporter`

### Dry run (skips git_agent and reporter — safe for local testing)

```bash
python pulse.py --dry-run
```

### Custom per-phase timeout

```bash
python pulse.py --timeout 600   # 10 minutes per phase
```

---

## Discord Bot

Start the bot:

```bash
python bot.py
```

Once running, the bot registers three slash commands in your server:

| Command | Description |
|---|---|
| `/run-pipeline` | Trigger a full pipeline run immediately |
| `/pulse-status` | Show the last run's result and next scheduled run time |
| `/brief <url>` | Generate a single brief from a tweet URL and push it to `git-agents-sync` |

The bot automatically runs the pipeline every **Sunday at 7:00 AM ET** and posts results to the configured Discord channel.

---

## Running as a Service (Linux)

To keep the bot running on a server after you close your terminal, use the included `systemd` service file:

```bash
# Copy and edit the service file to match your paths
sudo cp pulse-bot.service /etc/systemd/system/

# Enable and start
sudo systemctl daemon-reload
sudo systemctl enable pulse-bot
sudo systemctl start pulse-bot

# Check logs
sudo journalctl -u pulse-bot -f
```

> **Note:** Edit `pulse-bot.service` to update the `WorkingDirectory` and `ExecStart` paths to match your server before copying.

---

## Requirements

- Python 3.11+
- A Twitter/X data API key ([twitterapi.io](https://twitterapi.io))
- An OpenRouter API key for LLM calls ([openrouter.ai](https://openrouter.ai))
- A Discord bot token and a channel to post to
