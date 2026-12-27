"""Commit-SHA repository cache lookup to avoid redundant cloning and embedding."""

import json
import logging
import os
import subprocess

from config import INDEX_FOLDER

logger = logging.getLogger(__name__)


def resolve_remote_head_sha(repo_url: str, timeout: int = 8) -> str | None:
    """Resolve the remote HEAD commit SHA via `git ls-remote` without cloning."""
    try:
        proc = subprocess.run(
            ["git", "ls-remote", repo_url, "HEAD"],
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=False,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            return None
        return proc.stdout.strip().split()[0]
    except (subprocess.TimeoutExpired, OSError) as exc:
        logger.debug("git ls-remote failed for %s: %s", repo_url, exc)
        return None


def find_cached_repository(repo_url: str, language: str, commit_sha: str | None) -> dict | None:
    """Return cached repo metadata if (repo_url, language, commit_sha) is already indexed."""
    if not commit_sha or not os.path.isdir(INDEX_FOLDER):
        return None

    normalized_url = repo_url.strip().rstrip("/").removesuffix(".git").lower()

    for fname in os.listdir(INDEX_FOLDER):
        if not fname.endswith(".meta.json"):
            continue
        meta_path = os.path.join(INDEX_FOLDER, fname)
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                meta = json.load(f)
        except (OSError, json.JSONDecodeError):
            continue

        cached_url = (meta.get("repo_url") or "").strip().rstrip("/").removesuffix(".git").lower()
        if (
            cached_url == normalized_url
            and meta.get("language") == language
            and meta.get("commit_sha") == commit_sha
        ):
            repo_id = meta.get("repo_id")
            index_ok = os.path.isfile(os.path.join(INDEX_FOLDER, f"{repo_id}.index"))
            graph_ok = os.path.isfile(os.path.join(INDEX_FOLDER, f"{repo_id}.graph.json"))
            if repo_id and index_ok and graph_ok:
                return meta
    return None
