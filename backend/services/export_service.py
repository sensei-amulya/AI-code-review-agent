"""SARIF v2.1.0, Markdown, and unified diff exporters for code review reports."""

import difflib
import json

_SARIF_LEVEL = {
    "critical": "error",
    "high": "error",
    "medium": "warning",
    "low": "note",
    "informational": "note",
}


def to_sarif(report: dict) -> dict:
    """Convert a code review report into SARIF v2.1.0 JSON format."""
    issues = report.get("issues", [])
    rules_map: dict[str, dict] = {}
    results: list[dict] = []

    for issue in issues:
        rule_id = str(issue.get("rule") or issue.get("title") or "AI-REVIEW")
        if rule_id not in rules_map:
            rules_map[rule_id] = {
                "id": rule_id,
                "name": issue.get("title") or rule_id,
                "shortDescription": {"text": issue.get("title") or rule_id},
                "fullDescription": {"text": issue.get("description") or ""},
                "help": {"text": issue.get("recommendation") or ""},
            }

        sev = (issue.get("severity") or "Medium").strip().lower()
        file_uri = issue.get("file_path") or issue.get("file") or "unknown"
        line = issue.get("line_number") or issue.get("start_line") or 1
        if not isinstance(line, int) or line < 1:
            line = 1

        results.append(
            {
                "ruleId": rule_id,
                "level": _SARIF_LEVEL.get(sev, "warning"),
                "message": {
                    "text": f"{issue.get('description', '')}\nRecommendation: {issue.get('recommendation', '')}".strip()
                },
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": file_uri},
                            "region": {"startLine": line},
                        }
                    }
                ],
            }
        )

    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "AI Code Review Agent",
                        "informationUri": "https://github.com/sensei-amulya/AI-code-review-agent",
                        "rules": list(rules_map.values()),
                    }
                },
                "results": results,
            }
        ],
    }


def to_markdown(report: dict) -> str:
    """Convert a code review report into a structured Markdown summary."""
    summary = report.get("summary", {})
    lines = [
        "# AI Code Review Report",
        "",
        f"- **Language:** `{report.get('language', 'unknown')}`",
        f"- **Frameworks:** {', '.join(report.get('frameworks') or ['Standard'])}",
        f"- **Overview:** {report.get('overview', '-')}",
        f"- **Overall Quality:** {report.get('overall_quality', '-')}",
        "",
        "## Severity Summary",
        "",
        "| Critical | High | Medium | Low | Informational |",
        "| :---: | :---: | :---: | :---: | :---: |",
        f"| {summary.get('critical', 0)} | {summary.get('high', 0)} | {summary.get('medium', 0)} | {summary.get('low', 0)} | {summary.get('informational', 0)} |",
        "",
        "## Findings",
        "",
    ]

    issues = report.get("issues", [])
    if not issues:
        lines.append("No issues found.")
    else:
        for idx, issue in enumerate(issues, start=1):
            fpath = issue.get("file_path") or issue.get("file") or "-"
            ln = issue.get("line_number") or issue.get("start_line") or "-"
            lines.extend(
                [
                    f"### {idx}. [{issue.get('severity', 'Medium')}] {issue.get('title') or issue.get('rule')}",
                    f"- **File:** `{fpath}:{ln}` | **Source:** `{issue.get('source', 'ai_review')}`",
                    f"- **Description:** {issue.get('description', '')}",
                    f"- **Recommendation:** {issue.get('recommendation', '')}",
                    "",
                ]
            )

    return "\n".join(lines)


def export_report(report: dict, fmt: str) -> tuple[str, str]:
    """Return (content_string, mime_type) for json, sarif, or markdown."""
    fmt_norm = (fmt or "json").strip().lower()
    if fmt_norm == "sarif":
        return json.dumps(to_sarif(report), indent=2), "application/sarif+json"
    if fmt_norm in {"md", "markdown"}:
        return to_markdown(report), "text/markdown"
    return json.dumps(report, indent=2), "application/json"


def generate_unified_diff(file_path: str, original_code: str, suggested_fix: str) -> str:
    """Generate a unified git-style patch between original code and suggested fix."""
    if not original_code or not suggested_fix:
        return ""
    orig_lines = original_code.splitlines(keepends=True)
    fix_lines = suggested_fix.splitlines(keepends=True)
    diff = difflib.unified_diff(
        orig_lines,
        fix_lines,
        fromfile=f"a/{file_path or 'file'}",
        tofile=f"b/{file_path or 'file'}",
        lineterm="",
    )
    return "\n".join(line.rstrip("\n") for line in diff)
