"""GitHub repository cloning and initial analysis route."""

from flask import Blueprint, jsonify, request

from detectors.language_validator import is_valid_github_url, validate_language
from services.github_service import clone_repository
from services.review_service import analyze_repository

github_bp = Blueprint("github", __name__)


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

    result = clone_repository(repo_url.strip())
    if not result["success"]:
        return jsonify(result), 500

    repo_id = result["repo_id"]
    repo_path = result["repository_path"]

    analysis = analyze_repository(repo_id, repo_path, language=language)

    result["language"] = analysis["language"]
    result["frameworks"] = analysis["frameworks"]
    result["total_code_files"] = analysis["scan"]["total_code_files"]
    result["total_chunks"] = len(analysis["chunks"])

    return jsonify(result), 200
