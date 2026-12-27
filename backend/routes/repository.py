from flask import Blueprint, jsonify, request
import os
import re

from services.neo4j_service import (
    get_repository_graph,
    get_node_details
)
from config import REPO_FOLDER
from detectors.language_validator import validate_language
from services.repository_scanner import scan_repository
from services.dependency_parser import parse_dependencies
from services.review_service import analyze_repository
from services.retriever_service import retrieve_chunks
from services.faiss_service import load_repo_metadata
from services.file_service import read_file
from services.graph_builder import build_local_graph, save_local_graph
from services.job_service import get_job
from services.parser_service import parse_repository

repository_bp = Blueprint("repository", __name__)
_SAFE_REPO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}$")


def _safe_repo_path(repo_id: str) -> str | None:
    if not repo_id or not _SAFE_REPO_ID_RE.match(repo_id):
        return None
    abs_root = os.path.abspath(REPO_FOLDER)
    target = os.path.abspath(os.path.join(abs_root, repo_id))
    if not target.startswith(abs_root + os.sep):
        return None
    return target


def _resolve_language(repo_id):
    lang = request.args.get("language")
    if lang:
        return validate_language(lang)
    meta = load_repo_metadata(repo_id) or {}
    return validate_language(meta.get("language") or "python")


@repository_bp.route("/repository/<repo_id>/files", methods=["GET"])
def list_repository_files(repo_id):

    repo_path = _safe_repo_path(repo_id)

    if not repo_path or not os.path.exists(repo_path):
        return jsonify({
            "success": False,
            "message": "Repository not found"
        }), 404

    try:
        lang = _resolve_language(repo_id)
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400

    scan_result = scan_repository(repo_path, language=lang)

    return jsonify({
        "success": True,
        "repo_id": repo_id,
        "language": lang,
        "total_files": scan_result["total_files"],
        "code_files": scan_result["code_files"],
        "metadata_files": scan_result["metadata_files"]
    })

@repository_bp.route("/repository/<repo_id>/dependencies", methods=["GET"])
def get_dependencies(repo_id):

    repo_path = _safe_repo_path(repo_id)

    if not repo_path or not os.path.exists(repo_path):
        return jsonify({
            "success": False,
            "message": "Repository not found"
        }), 404

    try:
        lang = _resolve_language(repo_id)
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400

    # Step 1: Scan repository
    scan_result = scan_repository(repo_path, language=lang)

    # Step 2: Parse dependencies
    dependencies = parse_dependencies(
        repo_path,
        scan_result["metadata_files"],
        language=lang,
    ) 
    
    return jsonify({
        "success": True,
        "repo_id": repo_id,
        "language": lang,
        "dependencies": dependencies
    })

@repository_bp.route("/repository/<repo_id>/file", methods=["GET"])
def get_file(repo_id):

    relative_path = request.args.get("path")

    if not relative_path:
        return jsonify({
            "success": False,
            "message": "Missing file path"
        }), 400

    repo_path = _safe_repo_path(repo_id)

    content = read_file(repo_path, relative_path) if repo_path else None

    if content is None:
        return jsonify({
            "success": False,
            "message": "File not found or not readable"
        }), 404 

    return jsonify({
        "success": True,
        "path": relative_path,
        "content": content
    })
    
@repository_bp.route("/repository/<repo_id>/analyze", methods=["GET"])
def analyze(repo_id):   
        
        repo_path = _safe_repo_path(repo_id)

        if not repo_path or not os.path.exists(repo_path):
            return jsonify({
                "success": False,
                "message": "Repository not found"
            }), 404

        try:
            lang = _resolve_language(repo_id)
        except ValueError as exc:
            return jsonify({"success": False, "message": str(exc)}), 400

        result = analyze_repository(repo_id, repo_path, language=lang)

        return jsonify({
            "success": True,
            "repo_id": repo_id,
            "language": lang,
            "analysis": result
        })


@repository_bp.route("/repository/<repo_id>/search", methods=["GET"])
def search_repository(repo_id):

    query = request.args.get("query")

    if not query:
        return jsonify({
            "success": False,
            "message": "Missing query"
        }), 400

    results = retrieve_chunks(
        repo_id,
        query
    )

    return jsonify({
        "success": True,
        "results": results
    })

@repository_bp.route("/repository/<repo_id>/graph", methods=["GET"])
def repository_graph(repo_id):

    graph = get_repository_graph(repo_id)

    if not graph.get("nodes"):
        repo_path = _safe_repo_path(repo_id)
        if repo_path and os.path.isdir(repo_path):
            lang = _resolve_language(repo_id)
            scan = scan_repository(repo_path, language=lang)
            parsed = parse_repository(repo_path, scan["code_files"], language=lang)
            deps = parse_dependencies(repo_path, scan["metadata_files"], language=lang, parsed_files=parsed)
            graph = build_local_graph(repo_id, parsed, deps, lang)
            save_local_graph(repo_id, graph)

    return jsonify({
        "success": True,
        "graph": graph
    })

@repository_bp.route("/node/<path:node_id>", methods=["GET"])
def node_details(node_id):

    details = get_node_details(node_id)

    if details is None:

        return jsonify({
            "success": False
        }),404

    return jsonify({

        "success":True,

        "details":details

    })


@repository_bp.route("/jobs/<job_id>", methods=["GET"])
def job_status(job_id):
    job = get_job(job_id)
    if job is None:
        return jsonify({"success": False, "message": "Job not found."}), 404
    return jsonify({"success": True, "job": job}), 200