"""Python static analysis scanners: Ruff, Bandit, and pip-audit."""

import json
import os

from security.base_scanner import find_executable, make_finding, run_scanner_command

_BANDIT_OWASP_MAP = {
    "B105": "A02: Cryptographic Failures",
    "B106": "A02: Cryptographic Failures",
    "B107": "A02: Cryptographic Failures",
    "B108": "A05: Security Misconfiguration",
    "B110": "A09: Security Logging and Monitoring Failures",
    "B201": "A05: Security Misconfiguration",
    "B301": "A08: Software and Data Integrity Failures",
    "B303": "A02: Cryptographic Failures",
    "B304": "A02: Cryptographic Failures",
    "B305": "A02: Cryptographic Failures",
    "B306": "A05: Security Misconfiguration",
    "B307": "A03: Injection",
    "B311": "A02: Cryptographic Failures",
    "B324": "A02: Cryptographic Failures",
    "B501": "A02: Cryptographic Failures",
    "B506": "A08: Software and Data Integrity Failures",
    "B602": "A03: Injection",
    "B603": "A03: Injection",
    "B608": "A03: Injection",
}


def run_ruff(repo_path: str) -> tuple[list[dict], dict]:
    """Run Ruff linter on Python files."""
    exe = find_executable("ruff")
    if not exe:
        return [], {"status": "unavailable", "message": "ruff is not installed"}

    code, stdout, stderr = run_scanner_command(
        [
            exe,
            "check",
            "--output-format",
            "json",
            "--no-fix",
            "--select",
            "F,E9,B,S",
            ".",
        ],
        cwd=repo_path,
    )
    if code == -1:
        return [], {"status": "error", "message": stderr}

    findings: list[dict] = []
    try:
        items = json.loads(stdout) if stdout.strip() else []
    except json.JSONDecodeError:
        return [], {"status": "error", "message": "Failed to parse ruff JSON output"}

    for item in items[:25]:
        rel_path = os.path.relpath(item.get("filename", ""), repo_path).replace("\\", "/")
        if rel_path.startswith(".."):
            rel_path = item.get("filename", "")
        loc = item.get("location", {})
        rule_code = item.get("code") or "RUFF"
        msg = item.get("message", "Code quality issue")
        is_security = rule_code.startswith("S")
        findings.append(
            make_finding(
                title=f"Ruff {rule_code}: {msg[:60]}",
                rule=rule_code,
                file_path=rel_path,
                line_number=loc.get("row"),
                severity="Medium" if is_security or rule_code.startswith(("F", "B")) else "Low",
                category="security" if is_security else "quality",
                description=msg,
                recommendation=f"Resolve Ruff rule {rule_code} in {rel_path}.",
                tool="ruff",
            )
        )

    return findings, {"status": "ok", "count": len(findings)}


def run_bandit(repo_path: str) -> tuple[list[dict], dict]:
    """Run Bandit security scanner on Python files."""
    exe = find_executable("bandit")
    if not exe:
        return [], {"status": "unavailable", "message": "bandit is not installed"}

    code, stdout, stderr = run_scanner_command(
        [exe, "-r", ".", "-f", "json", "-q", "-x", ".venv,venv,node_modules,.git,dist,build"],
        cwd=repo_path,
    )
    if code == -1:
        return [], {"status": "error", "message": stderr}

    findings: list[dict] = []
    try:
        data = json.loads(stdout) if stdout.strip() else {}
    except json.JSONDecodeError:
        return [], {"status": "error", "message": "Failed to parse bandit JSON output"}

    for item in data.get("results", []):
        rel_path = item.get("filename", "").lstrip("./").replace("\\", "/")
        test_id = item.get("test_id", "BANDIT")
        owasp = _BANDIT_OWASP_MAP.get(test_id, "A04: Insecure Design")
        findings.append(
            make_finding(
                title=f"Bandit {test_id}: {item.get('test_name', 'Security Issue')}",
                rule=test_id,
                file_path=rel_path,
                line_number=item.get("line_number"),
                severity=item.get("issue_severity", "Medium"),
                category="security",
                owasp_category=owasp,
                description=item.get("issue_text", ""),
                recommendation=f"Address Bandit {test_id} ({item.get('more_info', '')}).".strip(),
                tool="bandit",
            )
        )

    return findings, {"status": "ok", "count": len(findings)}


def run_pip_audit(repo_path: str) -> tuple[list[dict], dict]:
    """Run pip-audit on requirements.txt if present."""
    exe = find_executable("pip-audit")
    if not exe:
        return [], {"status": "unavailable", "message": "pip-audit is not installed"}

    req_file = os.path.join(repo_path, "requirements.txt")
    if not os.path.isfile(req_file):
        return [], {"status": "skipped", "message": "No requirements.txt found"}

    code, stdout, stderr = run_scanner_command(
        [exe, "-r", req_file, "-f", "json", "--progress-spinner", "off"],
        cwd=repo_path,
        timeout=60,
    )
    if code == -1:
        return [], {"status": "error", "message": stderr}

    findings: list[dict] = []
    try:
        data = json.loads(stdout) if stdout.strip() else {}
    except json.JSONDecodeError:
        return [], {"status": "skipped", "message": stderr.strip() or "pip-audit could not resolve environment"}

    deps = data.get("dependencies", []) if isinstance(data, dict) else []
    for dep in deps:
        for vuln in dep.get("vulns", []):
            vuln_id = vuln.get("id", "CVE")
            fix_versions = ", ".join(vuln.get("fix_versions", []))
            findings.append(
                make_finding(
                    title=f"Vulnerable dependency: {dep.get('name')} ({vuln_id})",
                    rule=vuln_id,
                    file_path="requirements.txt",
                    line_number=None,
                    severity="High",
                    category="dependency",
                    owasp_category="A06: Vulnerable and Outdated Components",
                    description=vuln.get("description") or f"Vulnerability {vuln_id} in {dep.get('name')}=={dep.get('version')}",
                    recommendation=(
                        f"Upgrade {dep.get('name')} to {fix_versions}."
                        if fix_versions
                        else f"Review or replace {dep.get('name')}."
                    ),
                    tool="pip-audit",
                )
            )

    return findings, {"status": "ok", "count": len(findings)}
