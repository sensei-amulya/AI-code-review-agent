"""GitHub repository cloning and initial analysis route (sync + optional async job)."""

from flask import Blueprint, g, jsonify, request

from detectors.language_validator import is_valid_github_url, validate_language
from services.auth_service import check_review_quota, record_usage_event
from services.cache_service import find_cached_repository, resolve_remote_head_sha
from services.github_service import clone_repository
from services.job_service import create_job, submit_job, update_job
from services.pr_service import fetch_pr_metadata, parse_github_pr_url
from services.review_service import analyze_repository

github_bp = Blueprint("github", __name__)


def _check_cache(repo_url: str, language: str) -> dict | None:
    remote_sha = resolve_remote_head_sha(repo_url)
    cached_meta = find_cached_repository(repo_url, language, remote_sha)
    if not cached_meta:
        return None
    repo_id = cached_meta["repo_id"]
    return {
        "success": True,
        "cached": True,
        "repo_id": repo_id,
        "repository_name": cached_meta.get("scan_summary", {}).get("repository") or repo_url.rstrip("/").split("/")[-1],
        "language": cached_meta.get("language", language),
        "frameworks": cached_meta.get("frameworks", []),
        "total_code_files": cached_meta.get("scan_summary", {}).get("total_code_files", 0),
        "total_chunks": cached_meta.get("total_chunks", 0),
        "commit_sha": remote_sha,
        "message": "Loaded cached repository index for latest commit.",
    }


def _clone_and_analyze(
    repo_url: str,
    language: str,
    job_id: str | None = None,
    max_files: int | None = None,
) -> dict:
    pr_parsed = parse_github_pr_url(repo_url)
    pr_info = None
    changed_files = None
    clone_url = repo_url
    branch = None

    if pr_parsed:
        if job_id:
            update_job(job_id, stage="fetching_pr", progress=15, message=f"Fetching PR #{pr_parsed['pr_number']} metadata...")
        pr_info = fetch_pr_metadata(pr_parsed["owner"], pr_parsed["repo"], pr_parsed["pr_number"])
        clone_url = pr_info["clone_url"]
        branch = pr_info.get("head_ref")
        changed_files = pr_info.get("changed_files")
    else:
        if job_id:
            update_job(job_id, stage="checking_cache", progress=10, message="Checking repository commit cache...")
        cached = _check_cache(repo_url, language)
        if cached:
            return cached

    if job_id:
        update_job(job_id, stage="cloning", progress=25, message="Cloning GitHub repository...")
    result = clone_repository(clone_url, branch=branch)
    if not result["success"]:
        raise RuntimeError(result.get("message", "Clone failed"))

    if job_id:
        update_job(job_id, stage="analyzing", progress=55, message="Parsing, scanning, and indexing code...")
    analysis = analyze_repository(
        result["repo_id"],
        result["repository_path"],
        language=language,
        repo_url=repo_url,
        commit_sha=result.get("commit_sha"),
        changed_files=changed_files,
        pr_info=pr_info,
        max_files=max_files,
    )
    return {
        "success": True,
        "repo_id": result["repo_id"],
        "repository_name": pr_info["title"] if pr_info else result.get("repository_name"),
        "repository_path": result.get("repository_path"),
        "language": analysis["language"],
        "frameworks": analysis["frameworks"],
        "total_code_files": analysis["scan"]["total_code_files"],
        "total_chunks": len(analysis["chunks"]),
        "commit_sha": result.get("commit_sha"),
        "pr_info": pr_info,
        "cached": analysis.get("cached", False),
        "message": (
            f"PR #{pr_info['pr_number']} diff analyzed ({analysis['scan']['total_code_files']} changed files)."
            if pr_info
            else result.get("message", "Repository cloned successfully.")
        ),
    }


def _run_clone_job(
    job_id: str,
    repo_url: str,
    language: str,
    user_id: str | None = None,
    max_files: int | None = None,
) -> dict:
    payload = _clone_and_analyze(repo_url, language, job_id=job_id, max_files=max_files)
    if user_id:
        record_usage_event(user_id=user_id, event_type="scan", repo_id=payload.get("repo_id", ""))
    return payload


@github_bp.route("/clone", methods=["POST"])
def clone_repo():
    data = request.get_json(silent=True) or {}

    repo_url = data.get("repo_url", "")
    if not is_valid_github_url(repo_url):
        return (
            jsonify(
                {
                    "success": False,
                    "message": "A valid GitHub repository URL (https://github.com/owner/repo) is required.",
                }
            ),
            400,
        )

    try:
        language = validate_language(data.get("language"))
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400

    user = getattr(g, "current_user", None)
    allowed, quota_info = check_review_quota(user)
    if not allowed:
        return jsonify({"success": False, **quota_info}), quota_info.get("status_code", 402)

    max_files = user["plan_details"]["max_files_per_repo"] if user else None
    user_id = user["id"] if user else None
    clean_url = repo_url.strip()
    is_async = bool(data.get("async")) or request.args.get("async", "").lower() == "true"

    if is_async:
        job = create_job("clone", {"repo_url": clean_url, "language": language})
        submit_job(job["job_id"], _run_clone_job, clean_url, language, user_id, max_files)
        return (
            jsonify(
                {
                    "success": True,
                    "async": True,
                    "job_id": job["job_id"],
                    "message": "Repository analysis queued.",
                }
            ),
            202,
        )

    try:
        payload = _clone_and_analyze(clean_url, language, max_files=max_files)
        if user_id:
            record_usage_event(user_id=user_id, event_type="scan", repo_id=payload.get("repo_id", ""))
        return jsonify(payload), 200
    except PermissionError as exc:
        return jsonify({"success": False, "message": str(exc)}), 402
    except RuntimeError as exc:
        return jsonify({"success": False, "message": str(exc)}), 500
