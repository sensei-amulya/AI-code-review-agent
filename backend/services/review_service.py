"""Unified multi-language code review orchestration pipeline."""

import os
from config import REPO_FOLDER
from detectors.language_validator import validate_language
from security.scanner_runner import _attach_code_snippets, run_static_analysis
from services.chunk_service import chunk_repository
from services.dependency_parser import parse_dependencies
from services.embedding_service import generate_embeddings
from services.faiss_service import create_index, load_repo_metadata, save_repo_metadata
from services.graph_builder import build_local_graph, load_local_graph, save_local_graph
from services.history_service import save_history
from services.llm_service import generate_review
from services.neo4j_service import (
    clear_repository,
    create_issue,
    store_class_relationships,
    store_dependency_graph,
    store_repository_graph,
)
from services.parser_service import parse_repository
from services.repository_scanner import scan_repository
from services.retriever_service import retrieve_with_graph_context


def analyze_repository(repo_id: str, repo_path: str, language: str) -> dict:
    """Run scanning, parsing, dependency detection, static analysis, Neo4j, and FAISS indexing."""
    lang = validate_language(language)

    scan = scan_repository(repo_path, language=lang)
    parsed = parse_repository(repo_path, scan["code_files"], language=lang)
    dependencies = parse_dependencies(
        repo_path=repo_path,
        metadata_files=scan["metadata_files"],
        language=lang,
        parsed_files=parsed,
    )
    static_analysis = run_static_analysis(repo_path, language=lang)

    # Update Neo4j Knowledge Graph (gracefully degrades if Neo4j is offline)
    clear_repository(repo_id)
    store_repository_graph(repo_id, parsed, language=lang)
    store_dependency_graph(repo_id, dependencies)
    store_class_relationships(parsed, repo_id=repo_id)

    local_graph = build_local_graph(repo_id, parsed, dependencies, lang)
    save_local_graph(repo_id, local_graph)

    chunks = chunk_repository(parsed, frameworks=dependencies.get("frameworks"))
    embedded_chunks = generate_embeddings(chunks)
    faiss_info = create_index(embedded_chunks, repo_id)

    repo_meta = {
        "repo_id": repo_id,
        "language": lang,
        "frameworks": dependencies.get("frameworks", []),
        "dependencies": {
            "packages": dependencies.get("packages", []),
            "package_managers": dependencies.get("package_managers", []),
        },
        "scan_summary": {
            "repository": scan["repository"],
            "total_code_files": scan["total_code_files"],
            "total_metadata_files": scan["total_metadata_files"],
            "total_files": scan["total_files"],
        },
        "static_analysis": static_analysis,
        "total_chunks": len(chunks),
    }
    save_repo_metadata(repo_id, repo_meta)

    return {
        "language": lang,
        "frameworks": dependencies.get("frameworks", []),
        "scan": scan,
        "dependencies": dependencies,
        "parsed_repository": parsed,
        "static_analysis": static_analysis,
        "chunks": embedded_chunks,
        "faiss": faiss_info,
    }


def review_repository(repo_id: str, query: str, language: str | None = None) -> dict:
    """Execute RAG retrieval + LLM review + combine with confirmed static analysis findings."""
    repo_meta = load_repo_metadata(repo_id) or {}
    lang = validate_language(language or repo_meta.get("language") or "python")
    frameworks = repo_meta.get("frameworks", [])
    static_analysis = repo_meta.get("static_analysis", {"findings": [], "tools_status": {}})
    static_findings = static_analysis.get("findings", [])
    _attach_code_snippets(os.path.join(REPO_FOLDER, repo_id), static_findings)

    rag_result = retrieve_with_graph_context(
        repo_id=repo_id,
        query=query,
        top_k=6,
        language=lang,
    )
    retrieved_chunks = rag_result["chunks"]
    cross_file_relationships = rag_result["cross_file_relationships"]

    ai_review = generate_review(
        query=query,
        retrieved_chunks=retrieved_chunks,
        language=lang,
        frameworks=frameworks,
        static_findings=static_findings,
        dependencies=repo_meta.get("dependencies"),
        cross_file_relationships=cross_file_relationships,
    )

    combined_issues = list(ai_review.get("issues", [])) + list(static_findings)
    severity_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3, "informational": 4}
    combined_issues.sort(
        key=lambda item: (
            severity_rank.get((item.get("severity") or "medium").strip().lower(), 2),
            0 if item.get("category") == "security" else (1 if item.get("source") == "ai_review" else 2),
        )
    )

    summary = {"critical": 0, "high": 0, "medium": 0, "low": 0, "informational": 0}
    for issue in combined_issues:
        sev_key = (issue.get("severity") or "Medium").strip().lower()
        if sev_key not in summary:
            sev_key = "medium"
        summary[sev_key] += 1

    # Persist issues to Neo4j
    for issue in combined_issues:
        create_issue(
            file_path=issue.get("file_path") or issue.get("file", ""),
            rule=issue.get("rule", ""),
            severity=issue.get("severity", ""),
            description=issue.get("description", ""),
            recommendation=issue.get("recommendation", ""),
            owasp=issue.get("owasp_category", ""),
            repo_id=repo_id,
        )

    scan_summary = repo_meta.get("scan_summary", {})
    report = {
        "overview": (
            f"Analyzed {scan_summary.get('total_code_files', 0)} {lang} source files "
            f"across {repo_meta.get('total_chunks', 0)} structural code chunks."
        ),
        "language": lang,
        "frameworks": frameworks,
        "project_structure": scan_summary,
        "overall_quality": ai_review.get("overall_quality", ""),
        "summary": summary,
        "issues": combined_issues,
        "dependency_analysis": repo_meta.get("dependencies", {}),
        "cross_file_context": {
            "relationships": cross_file_relationships,
            "related_files": rag_result["related_files"],
        },
        "static_tools_status": static_analysis.get("tools_status", {}),
        "recommendations": ai_review.get("recommendations", []),
        "llm_error": ai_review.get("llm_error"),
    }

    result = {
        "review": report,
        "retrieved_chunks": retrieved_chunks,
    }

    save_history(
        repo_id=repo_id,
        repo_path="",
        query=query,
        review=result,
    )

    return result
