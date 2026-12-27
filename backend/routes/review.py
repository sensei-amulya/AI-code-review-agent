"""Code review execution and export routes."""

from flask import Blueprint, Response, g, jsonify, request

from detectors.language_validator import validate_language
from services.auth_service import check_review_quota, record_usage_event
from services.export_service import export_report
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

    user = getattr(g, "current_user", None)
    allowed, quota_info = check_review_quota(user)
    if not allowed:
        return jsonify({"success": False, **quota_info}), quota_info.get("status_code", 402)

    result = review_repository(
        repo_id=repo_id,
        query=query,
        language=language,
        user_id=user["id"] if user else None,
    )
    if user:
        usage_meta = result.get("review", {}).get("usage") or {}
        record_usage_event(
            user_id=user["id"],
            event_type="review",
            repo_id=repo_id,
            total_tokens=usage_meta.get("total_tokens", 0),
            model=usage_meta.get("model", ""),
        )
    return jsonify(result), 200


@review_bp.route("/review/export", methods=["POST"])
def export_review():
    data = request.get_json(silent=True) or {}
    report = data.get("review")
    fmt = data.get("format", "json")

    if not isinstance(report, dict):
        return jsonify({"success": False, "message": "review object is required."}), 400

    content, mime = export_report(report, fmt)
    return Response(content, status=200, mimetype=mime)
