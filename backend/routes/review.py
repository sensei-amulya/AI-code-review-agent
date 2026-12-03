"""Code review execution route."""

from flask import Blueprint, jsonify, request

from detectors.language_validator import validate_language
from services.review_service import review_repository

review_bp = Blueprint("review", __name__)


@review_bp.route("/review", methods=["POST"])
def review():
    data = request.get_json(silent=True) or {}

    repo_id = data.get("repo_id")
    query = data.get("query") or "Generate a complete code review and security report."
    language = data.get("language")

    if not repo_id:
        return jsonify({"success": False, "message": "repo_id is required."}), 400

    if language is not None:
        try:
            language = validate_language(language)
        except ValueError as exc:
            return jsonify({"success": False, "message": str(exc)}), 400

    result = review_repository(repo_id=repo_id, query=query, language=language)
    return jsonify(result), 200
