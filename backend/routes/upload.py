"""ZIP repository upload and initial analysis route."""

import os
from flask import Blueprint, jsonify, request

from config import REPO_FOLDER
from detectors.language_validator import validate_language
from services.review_service import analyze_repository
from services.zip_service import extract_zip, save_zip

upload_bp = Blueprint("upload", __name__)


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

    try:
        zip_path = save_zip(file)
        repo_id, repo_path = extract_zip(zip_path, REPO_FOLDER)

        if os.path.exists(zip_path):
            os.remove(zip_path)

        analysis = analyze_repository(repo_id, repo_path, language=language)

        return (
            jsonify(
                {
                    "success": True,
                    "message": "Repository uploaded and analyzed successfully.",
                    "repo_id": repo_id,
                    "repository_path": repo_path,
                    "source": "zip",
                    "language": analysis["language"],
                    "frameworks": analysis["frameworks"],
                    "total_code_files": analysis["scan"]["total_code_files"],
                }
            ),
            200,
        )

    except Exception as exc:
        return jsonify({"success": False, "error": str(exc), "message": str(exc)}), 500
