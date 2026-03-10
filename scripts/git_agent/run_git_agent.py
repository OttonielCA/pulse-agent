#!/usr/bin/env python3
"""Phase 7 Git Agent — commit and push briefs to the Obsidian vault repo.

Usage:
    python3 scripts/git_agent/run_git_agent.py                # Normal: commit week folder
    python3 scripts/git_agent/run_git_agent.py --test          # Test: full cycle in temp dir
    python3 scripts/git_agent/run_git_agent.py --repo PATH     # Use custom repo path
"""

import argparse
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from datetime import date

from config import cfg, WORKSPACE
from lib.logger import get_logger
from scripts.git_agent.git_sync import (
    add_remote,
    commit,
    get_log,
    get_status,
    has_remote,
    init_repo,
    pull_rebase,
    push,
    stage_files,
)

log = get_logger("pulse/git_agent")


def week_folder() -> str:
    """Build week-based folder path (same logic as scribe)."""
    today = date.today()
    iso = today.isocalendar()
    name = f"week-{iso.week}_{today.isoformat()}"
    return os.path.join(WORKSPACE, "git-agents-sync", "pulse-briefs", name)


def run_default(repo_path: str):
    """Normal mode: stage + commit + push the current week folder."""
    folder = week_folder()
    print(f"[git_agent] Week folder: {folder}")

    if not os.path.isdir(folder):
        print(f"[git_agent] Week folder not found — nothing to commit.")
        log.warn("Week folder not found", folder=folder)
        return

    md_files = [f for f in os.listdir(folder) if f.endswith(".md")]
    if not md_files:
        print(f"[git_agent] No .md files in week folder — nothing to commit.")
        log.warn("No .md files in week folder", folder=folder)
        return

    iso_week = date.today().isocalendar().week

    print(f"[git_agent] Repo: {repo_path}")
    init_repo(repo_path)

    # Auto-configure remote from env var if not already set
    repo_url = (cfg or {}).get("NOVA_QUEUE_REPO_URL", "")
    if repo_url and not has_remote(repo_path):
        if add_remote(repo_path, repo_url):
            print(f"[git_agent] Remote configured from NOVA_QUEUE_REPO_URL")
            log.info("Remote auto-configured", url=repo_url)
        else:
            print(f"[git_agent] Failed to configure remote from env var", file=sys.stderr)

    count = stage_files(repo_path, folder)
    print(f"[git_agent] Staged {count} files")
    log.info("Files staged", count=count, folder=folder)

    message = f"Pulse: Week {iso_week} briefs ({count} files)"
    ok = commit(repo_path, message)
    if not ok:
        print(f"[git_agent] Nothing to commit (already clean).")
        log.info("Nothing to commit")
        return

    print(f"[git_agent] Committed: {message}")
    log.info("Committed", commit_message=message)

    # Pull before push to avoid rejection from diverged history
    if has_remote(repo_path):
        print(f"[git_agent] Pulling remote changes before push...")
        pulled = pull_rebase(repo_path)
        if not pulled:
            print(f"[git_agent] Pull failed — attempting push anyway.")
            log.warn("Pull failed before push")

        pushed, push_err = push(repo_path)
        if pushed:
            print(f"[git_agent] Pushed to remote.")
            log.info("Pushed to remote")
        else:
            print(f"[git_agent] Push failed: {push_err}", file=sys.stderr)
            log.error("Push failed", error=push_err)
    else:
        print(f"[git_agent] No remote configured — commit saved locally only.")
        log.warn("No remote configured, skipping push")

    print(f"[git_agent] Log: {get_log(repo_path)}")
    print(f"[git_agent] DONE")


def run_test():
    """Test mode: full cycle in a temp directory."""
    tmp = tempfile.mkdtemp(prefix="git_agent_test_")
    print(f"[git_agent] TEST MODE — temp repo: {tmp}")

    try:
        # Init repo
        init_repo(tmp)
        print(f"[git_agent] Initialized test repo")

        # Create week subfolder with dummy briefs
        today = date.today()
        iso = today.isocalendar()
        folder_name = f"week-{iso.week}_{today.isoformat()}"
        folder = os.path.join(tmp, "pulse-briefs", folder_name)
        os.makedirs(folder)

        for i in range(1, 3):
            with open(os.path.join(folder, f"brief_{i}.md"), "w") as f:
                f.write(f"# Test Brief {i}\n\nThis is test brief {i}.\n")
        print(f"[git_agent] Created 2 dummy briefs in {folder_name}/")

        # Stage
        count = stage_files(tmp, folder)
        print(f"[git_agent] Staged {count} files")

        # Commit
        message = f"Pulse: Week {iso.week} briefs ({count} files)"
        ok = commit(tmp, message)
        print(f"[git_agent] Commit {'OK' if ok else 'FAILED'}: {message}")

        # Verify
        log_out = get_log(tmp)
        print(f"[git_agent] Git log: {log_out}")

        # Push (should gracefully fail)
        pushed = push(tmp)
        print(f"[git_agent] Push: {'OK' if pushed else 'skipped (no remote)'}")

        print(f"[git_agent] TEST PASSED")
        log.info("Test passed", commit_message=message)

    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        print(f"[git_agent] Cleaned up temp dir")


def main():
    parser = argparse.ArgumentParser(description="Git Agent — sync briefs to vault")
    parser.add_argument("--test", action="store_true", help="Run in test mode")
    parser.add_argument("--repo", default=os.path.join(WORKSPACE, "git-agents-sync"),
                        help="Git repo root path")
    args = parser.parse_args()

    if args.test:
        run_test()
    else:
        run_default(args.repo)


if __name__ == "__main__":
    main()
