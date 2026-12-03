"""Common schema and safe subprocess helpers for static analysis scanners."""

import os
import shutil
import subprocess
import sys

VALID_SEVERITIES = {"Critical", "High", "Medium", "Low", "Informational"}


def find_executable(name: str) -> str | None:
    """Locate an executable in the current Python venv bin or system PATH."""
    venv_bin = os.path.dirname(sys.executable)
    candidate = os.path.join(venv_bin, name)
    if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
        return candidate
    return shutil.which(name)


def run_scanner_command(cmd: list[str], cwd: str | None = None, timeout: int = 45) -> tuple[int, str, str]:
    """Run a scanner command safely without shell=True and with a strict timeout."""
    try:
        proc = subprocess.run(
            cmd,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=False,
        )
        return proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired:
        return -1, "", f"Scanner timed out after {timeout}s"
    except OSError as exc:
        return -1, "", str(exc)


def normalize_severity(raw: str | None) -> str:
    """Map tool-specific severity strings to Critical/High/Medium/Low/Informational."""
    val = (raw or "").strip().lower()
    if val in {"critical", "error"}:
        return "Critical" if val == "critical" else "High"
    if val in {"high"}:
        return "High"
    if val in {"medium", "warning", "warn"}:
        return "Medium"
    if val in {"low"}:
        return "Low"
    if val in {"info", "informational", "note"}:
        return "Informational"
    return "Medium"


def make_finding(
    *,
    title: str,
    file_path: str,
    line_number: int | None,
    severity: str,
    category: str,
    description: str,
    recommendation: str,
    tool: str,
    rule: str | None = None,
    owasp_category: str = "",
    suggested_fix: str = "",
) -> dict:
    """Construct a normalized finding dictionary shared by scanners and LLM."""
    norm_sev = normalize_severity(severity)
    ln = line_number if isinstance(line_number, int) and line_number > 0 else None
    return {
        "title": title,
        "rule": rule or title,
        "file": file_path,
        "file_path": file_path,
        "line_number": ln,
        "start_line": ln,
        "end_line": ln,
        "severity": norm_sev,
        "category": category,
        "owasp_category": owasp_category,
        "description": description,
        "recommendation": recommendation,
        "suggested_fix": suggested_fix,
        "source": "static_analysis",
        "tool": tool,
    }
