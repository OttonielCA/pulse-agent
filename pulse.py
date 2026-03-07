#!/usr/bin/env python3
"""Pulse pipeline orchestrator.

Runs all pipeline phases sequentially via subprocess. Handles retries,
timeouts, and partial failures. Writes last_run.json for bot status queries.

Usage:
    python pulse.py                     # Full pipeline run
    python pulse.py --phase scout       # Run a single phase
    python pulse.py --dry-run           # Skip git_agent and reporter
    python pulse.py --timeout 600       # Per-phase timeout in seconds
"""

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from config import WORKSPACE
from lib.logger import get_logger

PHASES = [
    ("scout",     "scripts/scout/run_scout.py",     []),
    ("enricher",  "scripts/enricher/run_enricher.py", []),
    ("analyzer",  "scripts/analyzer/run_analyzer.py",  ["--full"]),
    ("expander",  "scripts/expander/run_expander.py", []),
    ("scorer",    "scripts/scorer/run_scorer.py",     ["--full"]),
    ("scribe",    "scripts/scribe/run_scribe.py",    ["--full"]),
    ("git_agent", "scripts/git_agent/run_git_agent.py", []),
    ("reporter",  "scripts/reporter/run_reporter.py", []),
]

DEFAULT_TIMEOUT = int(os.environ.get("PULSE_PHASE_TIMEOUT", 900))  # 15 min
MAX_RETRIES = 2
DRY_RUN_SKIP = {"git_agent", "reporter"}

log = get_logger("pulse/orchestrator")
LAST_RUN_FILE = WORKSPACE / "last_run.json"


def run_phase(name: str, script: str, timeout: int, dry_run: bool, extra_args: list = None) -> dict:
    """Run a single phase with retry logic. Returns a result dict."""
    if dry_run and name in DRY_RUN_SKIP:
        print(f"[pulse] --dry-run: skipping {name}")
        log.info("Phase skipped (dry-run)", phase=name)
        return {"phase": name, "status": "skipped", "retries": 0}

    cmd = [sys.executable, str(PROJECT_ROOT / script)] + (extra_args or [])

    for attempt in range(MAX_RETRIES + 1):
        start = time.time()
        print(f"[pulse] Phase: {name} (attempt {attempt + 1}/{MAX_RETRIES + 1})")
        log.info("Phase starting", phase=name, attempt=attempt + 1)

        try:
            env = os.environ.copy()
            env["PYTHONUTF8"] = "1"
            result = subprocess.run(
                cmd,
                cwd=str(PROJECT_ROOT),
                timeout=timeout,
                text=True,
                env=env,
            )
            elapsed = time.time() - start

            if result.returncode == 0:
                print(f"[pulse] Phase {name} OK ({elapsed:.1f}s)")
                log.info("Phase completed", phase=name, elapsed=round(elapsed, 1), attempt=attempt + 1)
                return {"phase": name, "status": "ok", "retries": attempt, "elapsed": round(elapsed, 1)}

            print(f"[pulse] Phase {name} failed (exit {result.returncode})", file=sys.stderr)
            log.warn("Phase failed", phase=name, exit_code=result.returncode, attempt=attempt + 1)

        except subprocess.TimeoutExpired:
            print(f"[pulse] Phase {name} timed out after {timeout}s", file=sys.stderr)
            log.warn("Phase timed out", phase=name, timeout=timeout, attempt=attempt + 1)

        except Exception as e:
            print(f"[pulse] Phase {name} error: {e}", file=sys.stderr)
            log.error("Phase error", phase=name, error=str(e), attempt=attempt + 1)

        if attempt < MAX_RETRIES:
            print(f"[pulse] Retrying {name} in 5s...")
            time.sleep(5)

    log.error("Phase gave up after retries", phase=name, max_retries=MAX_RETRIES)
    return {"phase": name, "status": "failed", "retries": MAX_RETRIES}


def save_last_run(results: list, dry_run: bool):
    os.makedirs(WORKSPACE, exist_ok=True)
    data = {
        "run_at": datetime.now().isoformat(),
        "dry_run": dry_run,
        "phases": results,
        "success": all(r["status"] in ("ok", "skipped") for r in results),
    }
    with open(LAST_RUN_FILE, "w") as f:
        json.dump(data, f, indent=2)


def main():
    parser = argparse.ArgumentParser(description="Pulse pipeline orchestrator")
    parser.add_argument("--phase", help="Run a single phase by name")
    parser.add_argument("--dry-run", action="store_true", help="Skip git_agent and reporter")
    parser.add_argument(
        "--timeout", type=int, default=DEFAULT_TIMEOUT,
        help=f"Per-phase timeout in seconds (default: {DEFAULT_TIMEOUT})"
    )
    args = parser.parse_args()

    phases = PHASES
    if args.phase:
        phases = [(n, s, a) for n, s, a in PHASES if n == args.phase]
        if not phases:
            valid = [n for n, _, __ in PHASES]
            print(f"[pulse] Unknown phase: {args.phase}. Valid: {valid}", file=sys.stderr)
            sys.exit(1)

    label = args.phase or "full pipeline"
    dry_label = " (dry-run)" if args.dry_run else ""
    print(f"[pulse] Starting {label}{dry_label}")
    log.info("Pipeline starting", phase=args.phase or "all", dry_run=args.dry_run, timeout=args.timeout)

    results = []
    for name, script, extra_args in phases:
        result = run_phase(name, script, args.timeout, args.dry_run, extra_args)
        results.append(result)
        if result["status"] == "failed":
            print(f"[pulse] {name} failed after {MAX_RETRIES} retries — continuing pipeline", file=sys.stderr)

    if not args.phase:
        save_last_run(results, args.dry_run)

    ok = sum(1 for r in results if r["status"] == "ok")
    failed = sum(1 for r in results if r["status"] == "failed")
    skipped = sum(1 for r in results if r["status"] == "skipped")
    print(f"\n[pulse] Done — {ok} OK, {failed} failed, {skipped} skipped")
    log.info("Pipeline complete", ok=ok, failed=failed, skipped=skipped)

    if failed > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
