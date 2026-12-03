"""Cross-language Semgrep security scanner."""

import json
import os

from security.base_scanner import find_executable, make_finding, run_scanner_command


def run_semgrep(repo_path: str) -> tuple[list[dict], dict]:
    """Run Semgrep security rules if semgrep is installed."""
    exe = find_executable("semgrep")
    if not exe:
        return [], {"status": "unavailable", "message": "semgrep is not installed"}

    code, stdout, stderr = run_scanner_command(
        [exe, "scan", "--json", "--config", "auto", "--quiet", "."],
        cwd=repo_path,
        timeout=60,
    )
    if code == -1:
        return [], {"status": "error", "message": stderr}

    findings: list[dict] = []
    try:
        data = json.loads(stdout) if stdout.strip() else {}
    except json.JSONDecodeError:
        return [], {"status": "error", "message": "Failed to parse semgrep JSON output"}

    for item in data.get("results", []):
        rel_path = os.path.relpath(item.get("path", ""), repo_path).replace("\\", "/")
        extra = item.get("extra", {})
        meta = extra.get("metadata", {})
        owasp_list = meta.get("owasp", [])
        owasp = owasp_list[0] if isinstance(owasp_list, list) and owasp_list else ""
        findings.append(
            make_finding(
                title=f"Semgrep: {item.get('check_id', 'Security Rule')}",
                rule=item.get("check_id", "semgrep"),
                file_path=rel_path,
                line_number=item.get("start", {}).get("line"),
                severity=extra.get("severity", "Medium"),
                category="security",
                owasp_category=owasp,
                description=extra.get("message", ""),
                recommendation="Review and remediate the flagged pattern.",
                tool="semgrep",
            )
        )

    return findings, {"status": "ok", "count": len(findings)}
