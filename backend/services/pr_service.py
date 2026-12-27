"""GitHub Pull Request metadata and changed-files fetcher for diff-only review mode."""

import re
import requests

_PR_URL_RE = re.compile(
    r"^https?://(?:www\.)?github\.com/([A-Za-z0-9._-]+)/([A-Za-z0-9._-]+)/pull/(\d+)(?:/.*)?$"
)


def parse_github_pr_url(url: str | None) -> dict | None:
    """Parse a GitHub Pull Request URL into owner, repo, and pr_number."""
    if not url or not isinstance(url, str):
        return None
    match = _PR_URL_RE.match(url.strip())
    if not match:
        return None
    return {
        "owner": match.group(1),
        "repo": match.group(2),
        "pr_number": int(match.group(3)),
    }


def fetch_pr_metadata(owner: str, repo: str, pr_number: int) -> dict:
    """Fetch public GitHub PR head branch, title, and changed file paths."""
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "Bugsniff-Reviewer"}
    base_api = f"https://api.github.com/repos/{owner}/{repo}/pulls/{pr_number}"

    pr_resp = requests.get(base_api, headers=headers, timeout=15)
    if pr_resp.status_code != 200:
        raise RuntimeError(f"Failed to fetch GitHub PR #{pr_number} (HTTP {pr_resp.status_code}).")
    pr_data = pr_resp.json()

    files_resp = requests.get(f"{base_api}/files?per_page=100", headers=headers, timeout=15)
    changed_files: list[str] = []
    if files_resp.status_code == 200:
        changed_files = [
            f["filename"]
            for f in files_resp.json()
            if isinstance(f, dict) and f.get("filename") and f.get("status") != "removed"
        ]

    head = pr_data.get("head") or {}
    head_repo = head.get("repo") or {}
    clone_url = head_repo.get("clone_url") or f"https://github.com/{owner}/{repo}.git"

    return {
        "pr_number": pr_number,
        "title": pr_data.get("title", f"PR #{pr_number}"),
        "html_url": pr_data.get("html_url", f"https://github.com/{owner}/{repo}/pull/{pr_number}"),
        "head_ref": head.get("ref"),
        "base_ref": (pr_data.get("base") or {}).get("ref"),
        "clone_url": clone_url,
        "changed_files": changed_files,
    }
