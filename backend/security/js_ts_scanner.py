"""JavaScript and TypeScript static analysis scanners: ESLint and npm audit."""

import json
import os

from security.base_scanner import find_executable, make_finding, run_scanner_command


def run_eslint(repo_path: str) -> tuple[list[dict], dict]:
    """Run ESLint on JS/TS files if eslint is available."""
    exe = find_executable("eslint")
    if not exe:
        local_eslint = os.path.join(repo_path, "node_modules", ".bin", "eslint")
        exe = local_eslint if os.path.isfile(local_eslint) else None

    if not exe:
        return [], {"status": "unavailable", "message": "eslint is not installed"}

    code, stdout, stderr = run_scanner_command(
        [exe, ".", "--format", "json", "--no-error-on-unmatched-pattern"],
        cwd=repo_path,
    )
    if code == -1:
        return [], {"status": "error", "message": stderr}

    findings: list[dict] = []
    try:
        files = json.loads(stdout) if stdout.strip() else []
    except json.JSONDecodeError:
        return [], {"status": "skipped", "message": stderr.strip() or "ESLint configuration not found"}

    for f_entry in files:
        rel_path = os.path.relpath(f_entry.get("filePath", ""), repo_path).replace("\\", "/")
        for msg in f_entry.get("messages", []):
            sev = "Medium" if msg.get("severity") == 2 else "Low"
            rule_id = msg.get("ruleId") or "eslint"
            findings.append(
                make_finding(
                    title=f"ESLint {rule_id}: {msg.get('message', '')[:60]}",
                    rule=rule_id,
                    file_path=rel_path,
                    line_number=msg.get("line"),
                    severity=sev,
                    category="quality",
                    description=msg.get("message", ""),
                    recommendation=f"Fix ESLint rule {rule_id}.",
                    tool="eslint",
                )
            )

    return findings, {"status": "ok", "count": len(findings)}


def run_npm_audit(repo_path: str) -> tuple[list[dict], dict]:
    """Run npm audit if package-lock.json and npm are available."""
    exe = find_executable("npm")
    if not exe:
        return [], {"status": "unavailable", "message": "npm is not installed"}

    lock_file = os.path.join(repo_path, "package-lock.json")
    if not os.path.isfile(lock_file):
        return [], {"status": "skipped", "message": "No package-lock.json found"}

    code, stdout, stderr = run_scanner_command(
        [exe, "audit", "--json"],
        cwd=repo_path,
        timeout=60,
    )
    if code == -1:
        return [], {"status": "error", "message": stderr}

    findings: list[dict] = []
    try:
        data = json.loads(stdout) if stdout.strip() else {}
    except json.JSONDecodeError:
        return [], {"status": "error", "message": "Failed to parse npm audit JSON output"}

    vulns = data.get("vulnerabilities", {})
    if isinstance(vulns, dict):
        for pkg_name, info in vulns.items():
            findings.append(
                make_finding(
                    title=f"Vulnerable npm package: {pkg_name}",
                    rule="npm-audit",
                    file_path="package-lock.json",
                    line_number=None,
                    severity=info.get("severity", "Medium"),
                    category="dependency",
                    owasp_category="A06: Vulnerable and Outdated Components",
                    description=f"Package '{pkg_name}' has known vulnerabilities (severity: {info.get('severity')}).",
                    recommendation=f"Run 'npm audit fix' or upgrade '{pkg_name}'.",
                    tool="npm-audit",
                )
            )

    return findings, {"status": "ok", "count": len(findings)}
