"""Unified static analysis and security scanner runner with deduplication."""

import os

from security.js_ts_scanner import run_eslint, run_npm_audit
from security.pattern_scanner import run_pattern_security_checks
from security.python_scanner import run_bandit, run_pip_audit, run_ruff
from security.semgrep_scanner import run_semgrep
from services.file_service import read_file


def run_static_analysis(repo_path: str, language: str) -> dict:
    """Execute language-appropriate static analysis tools and deduplicate findings."""
    all_findings: list[dict] = []
    tools_status: dict[str, dict] = {}

    # Always run built-in OWASP static security checks for the selected language
    pattern_findings, tools_status["security_checks"] = run_pattern_security_checks(
        repo_path, language
    )
    all_findings.extend(pattern_findings)

    if language == "python":
        ruff_findings, tools_status["ruff"] = run_ruff(repo_path)
        bandit_findings, tools_status["bandit"] = run_bandit(repo_path)
        pip_findings, tools_status["pip_audit"] = run_pip_audit(repo_path)
        all_findings.extend(ruff_findings + bandit_findings + pip_findings)
    elif language in {"javascript", "typescript"}:
        eslint_findings, tools_status["eslint"] = run_eslint(repo_path)
        npm_findings, tools_status["npm_audit"] = run_npm_audit(repo_path)
        all_findings.extend(eslint_findings + npm_findings)

    semgrep_findings, tools_status["semgrep"] = run_semgrep(repo_path)
    all_findings.extend(semgrep_findings)

    deduped = _deduplicate_findings(all_findings)
    _attach_code_snippets(repo_path, deduped)
    return {
        "findings": deduped,
        "tools_status": tools_status,
        "total": len(deduped),
    }


def _attach_code_snippets(repo_path: str, findings: list[dict], context_lines: int = 5) -> None:
    """Attach surrounding source lines to static findings so View Code always has context."""
    file_cache: dict[str, list[str]] = {}
    for item in findings:
        if item.get("code"):
            continue
        rel_path = item.get("file_path") or item.get("file") or ""
        ln = item.get("line_number")
        if not rel_path or not isinstance(ln, int) or ln <= 0:
            continue
        if rel_path not in file_cache:
            content = read_file(repo_path, rel_path)
            file_cache[rel_path] = content.splitlines() if content else []
        lines = file_cache[rel_path]
        if not lines:
            continue
        start = max(1, ln - context_lines)
        end = min(len(lines), ln + context_lines)
        snippet = "\n".join(
            f"{'>' if idx == ln else ' '} {idx:4d} | {lines[idx - 1]}"
            for idx in range(start, end + 1)
        )
        item["code"] = snippet
        item["start_line"] = start
        item["end_line"] = end


def _deduplicate_findings(findings: list[dict]) -> list[dict]:
    seen: set[tuple] = set()
    unique: list[dict] = []
    for item in findings:
        key = (
            item.get("file_path", ""),
            item.get("line_number"),
            item.get("rule", ""),
            (item.get("description", "") or "")[:80],
        )
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique
