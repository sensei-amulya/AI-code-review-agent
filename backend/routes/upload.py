"""ZIP repository upload and initial analysis route (sync + optional async job)."""

import os
from flask import Blueprint, g, jsonify, request

from config import REPO_FOLDER
from detectors.language_validator import validate_language
from services.auth_service import check_review_quota, record_usage_event
from services.job_service import create_job, submit_job, update_job
from services.review_service import analyze_repository
from services.zip_service import extract_zip, save_zip

upload_bp = Blueprint("upload", __name__)


def _run_upload_job(
    job_id: str,
    zip_path: str,
    filename: str,
    language: str,
    user_id: str | None = None,
    max_files: int | None = None,
) -> dict:
    try:
        update_job(job_id, stage="extracting", progress=25, message="Extracting ZIP archive...")
        repo_id, repo_path = extract_zip(zip_path, REPO_FOLDER)
    finally:
        if zip_path and os.path.exists(zip_path):
            os.remove(zip_path)

    update_job(job_id, stage="analyzing", progress=60, message="Parsing, scanning, and indexing code...")
    analysis = analyze_repository(repo_id, repo_path, language=language, max_files=max_files)
    if user_id:
        record_usage_event(user_id=user_id, event_type="scan", repo_id=repo_id)
    return {
        "success": True,
        "message": "Repository uploaded and analyzed successfully.",
        "repo_id": repo_id,
        "repository_name": filename,
        "source": "zip",
        "language": analysis["language"],
        "frameworks": analysis["frameworks"],
        "total_code_files": analysis["scan"]["total_code_files"],
        "total_chunks": len(analysis["chunks"]),
    }


@upload_bp.route("/upload", methods=["POST"])
def upload_repository():
    if "file" not in request.files:
        return jsonify({"success": False, "error": "No file uploaded"}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"success": False, "error": "No file selected"}), 400

    if not file.filename.lower().endswith(".zip"):
        return jsonify({"success": False, "error": "Only ZIP files are allowed."}), 400

    try:
        language = validate_language(request.form.get("language"))
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc), "message": str(exc)}), 400

    user = getattr(g, "current_user", None)
    allowed, quota_info = check_review_quota(user)
    if not allowed:
        return jsonify({"success": False, **quota_info}), quota_info.get("status_code", 402)

    max_files = user["plan_details"]["max_files_per_repo"] if user else None
    user_id = user["id"] if user else None

    is_async = (
        request.form.get("async", "").strip().lower() == "true"
        or request.args.get("async", "").strip().lower() == "true"
    )

    zip_path = None
    try:
        zip_path = save_zip(file)
        if is_async:
            job = create_job("upload", {"filename": file.filename, "language": language})
            submit_job(job["job_id"], _run_upload_job, zip_path, file.filename, language, user_id, max_files)
            return (
                jsonify(
                    {
                        "success": True,
                        "async": True,
                        "job_id": job["job_id"],
                        "message": "ZIP analysis queued.",
                    }
                ),
                202,
            )

        repo_id, repo_path = extract_zip(zip_path, REPO_FOLDER)
        analysis = analyze_repository(repo_id, repo_path, language=language, max_files=max_files)
        if user_id:
            record_usage_event(user_id=user_id, event_type="scan", repo_id=repo_id)

        return (
            jsonify(
                {
                    "success": True,
                    "message": "Repository uploaded and analyzed successfully.",
                    "repo_id": repo_id,
                    "repository_path": repo_path,
                    "repository_name": file.filename,
                    "source": "zip",
                    "language": analysis["language"],
                    "frameworks": analysis["frameworks"],
                    "total_code_files": analysis["scan"]["total_code_files"],
                    "total_chunks": len(analysis["chunks"]),
                }
            ),
            200,
        )

    except PermissionError as exc:
        return jsonify({"success": False, "error": str(exc), "message": str(exc)}), 402
    except Exception as exc:
        return jsonify({"success": False, "error": str(exc), "message": str(exc)}), 500
    finally:
        if not is_async and zip_path and os.path.exists(zip_path):
            os.remove(zip_path)
