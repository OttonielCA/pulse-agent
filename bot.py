#!/usr/bin/env python3
"""Pulse Discord bot.

Slash commands:
  /run-pipeline  — trigger a full pipeline run on demand
  /pulse-status  — show last run status and next scheduled time

Scheduled run: every Sunday at 7:00 AM ET (America/Toronto) via APScheduler.
"""

import asyncio
import json
import os
import sys
from pathlib import Path

import discord
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from discord import app_commands

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from config import cfg, WORKSPACE
from lib.logger import get_logger

if not cfg:
    print("[bot] Config load failed — check .env", file=sys.stderr)
    sys.exit(1)

BOT_TOKEN = cfg["DISCORD_BOT_TOKEN"]
CHANNEL_ID = int(cfg["DISCORD_CHANNEL_ID"])
LAST_RUN_FILE = WORKSPACE / "last_run.json"

log = get_logger("pulse/bot")

intents = discord.Intents.default()
client = discord.Client(intents=intents)
tree = app_commands.CommandTree(client)
scheduler = AsyncIOScheduler(timezone="America/Toronto")

_pipeline_running = False


# ---------------------------------------------------------------------------
# Slash commands
# ---------------------------------------------------------------------------

@tree.command(name="run-pipeline", description="Trigger a full Pulse pipeline run")
@app_commands.describe(dry_run="Skip git push and Discord send (for testing)")
async def cmd_run_pipeline(interaction: discord.Interaction, dry_run: bool = False):
    global _pipeline_running
    if _pipeline_running:
        await interaction.response.send_message("Pipeline is already running.", ephemeral=True)
        return
    label = " (dry run)" if dry_run else ""
    await interaction.response.send_message(f"Pulse pipeline starting{label}...")
    asyncio.create_task(_run_pipeline(interaction.channel, dry_run=dry_run))


@tree.command(name="pulse-status", description="Show last run status and next scheduled run")
async def cmd_pulse_status(interaction: discord.Interaction):
    await interaction.response.send_message(_build_status_message())


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _build_status_message() -> str:
    if not LAST_RUN_FILE.exists():
        return "No pipeline run on record yet."
    try:
        with open(LAST_RUN_FILE) as f:
            data = json.load(f)
    except Exception:
        return "Could not read last run data."

    run_at = data.get("run_at", "?")
    success = data.get("success", False)
    phases = data.get("phases", [])
    ok = sum(1 for p in phases if p["status"] == "ok")
    failed = sum(1 for p in phases if p["status"] == "failed")
    skipped = sum(1 for p in phases if p["status"] == "skipped")
    status_icon = "OK" if success else "FAILED"

    return (
        f"**Pulse Status**\n"
        f"Last run: {run_at} — **{status_icon}**\n"
        f"Phases: {ok} OK, {failed} failed, {skipped} skipped\n"
        f"Next scheduled: Sunday 7:00 AM ET"
    )


async def _run_pipeline(channel: discord.abc.Messageable | None, dry_run: bool = False):
    """Run pulse.py as a subprocess and report back to the channel."""
    global _pipeline_running
    _pipeline_running = True
    log.info("Pipeline run triggered", dry_run=dry_run)
    try:
        args = [sys.executable, str(PROJECT_ROOT / "pulse.py")]
        if dry_run:
            args.append("--dry-run")
        proc = await asyncio.create_subprocess_exec(
            *args,
            cwd=str(PROJECT_ROOT),
            env={**os.environ, "PYTHONUTF8": "1"},
        )
        await proc.wait()
        if proc.returncode == 0:
            log.info("Pipeline run completed successfully")
            if channel:
                await channel.send("Pulse pipeline completed successfully.")
        else:
            log.warn("Pipeline run finished with errors", exit_code=proc.returncode)
            if channel:
                await channel.send(f"Pulse pipeline finished with errors (exit {proc.returncode}).")
    except Exception as e:
        log.error("Pipeline run exception", error=str(e))
        if channel:
            await channel.send(f"Pulse pipeline error: {e}")
    finally:
        _pipeline_running = False


async def _scheduled_run():
    """Cron-triggered pipeline run. Sends heartbeat fail alert if it can't start."""
    channel = client.get_channel(CHANNEL_ID)
    log.info("Scheduled run starting")
    try:
        if channel:
            await channel.send("Pulse scheduled run starting (Sunday 7 AM ET)...")
        await _run_pipeline(channel)
    except Exception as e:
        log.error("Scheduled run failed to start", error=str(e))
        if channel:
            await channel.send(f"**Pulse heartbeat failed** — pipeline could not start: {e}")


# ---------------------------------------------------------------------------
# Bot lifecycle
# ---------------------------------------------------------------------------

@client.event
async def on_ready():
    guild_id = (cfg or {}).get("DISCORD_GUILD_ID", "")
    if guild_id:
        guild = discord.Object(id=int(guild_id))
        tree.copy_global_to(guild=guild)
        synced = await tree.sync(guild=guild)
        print(f"[bot] Slash commands synced to guild {guild_id} (instant): {[c.name for c in synced]}")
    else:
        await tree.sync()
        print("[bot] Slash commands synced globally (may take up to 1hr)")
    scheduler.add_job(
        _scheduled_run,
        CronTrigger(day_of_week="sun", hour=7, minute=0),
    )
    scheduler.start()
    log.info("Bot ready", user=str(client.user))
    print(f"[bot] Logged in as {client.user}")
    print("[bot] Scheduler registered: Sunday 7:00 AM ET")


client.run(BOT_TOKEN)
