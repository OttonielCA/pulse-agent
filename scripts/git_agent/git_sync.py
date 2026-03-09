#!/usr/bin/env python3
"""Git operations for syncing briefs to the Obsidian vault repo."""

import os
import subprocess


def _run(cmd: list[str], cwd: str) -> subprocess.CompletedProcess:
    """Run a git command and return the result."""
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def init_repo(repo_path: str) -> bool:
    """Initialize a git repo if .git/ doesn't exist. Returns success."""
    if os.path.isdir(os.path.join(repo_path, ".git")):
        return True
    os.makedirs(repo_path, exist_ok=True)
    result = _run(["git", "init"], cwd=repo_path)
    return result.returncode == 0


def stage_files(repo_path: str, folder_path: str) -> int:
    """Stage all .md files in folder_path. Returns count staged."""
    md_files = [f for f in os.listdir(folder_path) if f.endswith(".md")]
    if not md_files:
        return 0
    paths = [os.path.join(folder_path, f) for f in md_files]
    result = _run(["git", "add"] + paths, cwd=repo_path)
    if result.returncode != 0:
        return 0
    return len(md_files)


def commit(repo_path: str, message: str) -> bool:
    """Commit staged changes. Returns False if nothing to commit."""
    result = _run(["git", "commit", "-m", message], cwd=repo_path)
    return result.returncode == 0


def has_remote(repo_path: str, remote: str = "origin") -> bool:
    """Return True if the named remote exists."""
    result = _run(["git", "remote", "get-url", remote], cwd=repo_path)
    return result.returncode == 0


def add_remote(repo_path: str, url: str, remote: str = "origin") -> bool:
    """Add a remote. Returns True on success."""
    result = _run(["git", "remote", "add", remote, url], cwd=repo_path)
    return result.returncode == 0


def pull_rebase(repo_path: str, remote: str = "origin", branch: str = "main") -> bool:
    """Pull with rebase to sync with remote before pushing. Returns True on success."""
    result = _run(["git", "pull", "--rebase", remote, branch], cwd=repo_path)
    return result.returncode == 0


def push(repo_path: str, remote: str = "origin", branch: str = "main") -> tuple[bool, str]:
    """Push to remote. Returns (success, error_message)."""
    result = _run(["git", "push", remote, branch], cwd=repo_path)
    if result.returncode == 0:
        return True, ""
    error = (result.stderr or result.stdout or "unknown error").strip()
    return False, error


def get_status(repo_path: str) -> str:
    """Return git status --short output."""
    result = _run(["git", "status", "--short"], cwd=repo_path)
    return result.stdout.strip()


def get_log(repo_path: str, n: int = 1) -> str:
    """Return git log --oneline output."""
    result = _run(["git", "log", "--oneline", f"-{n}"], cwd=repo_path)
    return result.stdout.strip()


def stage_file(repo_path: str, filepath: str) -> bool:
    """Stage a single file by absolute path. Returns True on success."""
    result = _run(["git", "add", filepath], cwd=repo_path)
    return result.returncode == 0
