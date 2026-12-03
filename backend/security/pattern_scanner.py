"""Built-in OWASP static security pattern scanner for Python, JS, TS, and C#."""

import os
import re

from detectors.language_validator import COMMON_IGNORE_DIRS, IGNORED_FILE_SUFFIXES, get_language_config
from security.base_scanner import make_finding

_COMMON_RULES = [
    {
        "id": "SEC-SECRET-001",
        "title": "Hardcoded Secret or Credential",
        "pattern": re.compile(
            r"""(?i)\b(password|passwd|pwd|secret|api_key|apikey|token|connectionstring)\s*[:=]\s*["'][^"']{6,}["']"""
        ),
        "severity": "High",
        "category": "security",
        "owasp": "A02: Cryptographic Failures",
        "description": "Potential hardcoded credential, API key, or connection string detected in source code.",
        "recommendation": "Move secrets to environment variables or a secure secrets manager (e.g., Key Vault, Secrets Manager).",
    },
    {
        "id": "SEC-CRYPTO-001",
        "title": "Weak Cryptographic Hash (MD5 / SHA1)",
        "pattern": re.compile(r"\b(MD5\.Create|SHA1\.Create|hashlib\.md5|hashlib\.sha1|createHash\(['\"](md5|sha1)['\"]\))"),
        "severity": "Medium",
        "category": "security",
        "owasp": "A02: Cryptographic Failures",
        "description": "Use of weak/broken cryptographic hash algorithm (MD5 or SHA-1).",
        "recommendation": "Use SHA-256/SHA-512 for integrity or bcrypt/Argon2/PBKDF2 for passwords.",
    },
    {
        "id": "SEC-TLS-001",
        "title": "Disabled TLS Certificate Verification",
        "pattern": re.compile(
            r"(verify\s*=\s*False|rejectUnauthorized\s*:\s*false|ServerCertificateCustomValidationCallback\s*=\s*[^;]*=>\s*true)"
        ),
        "severity": "High",
        "category": "security",
        "owasp": "A02: Cryptographic Failures",
        "description": "TLS/SSL certificate validation is disabled, exposing connections to MITM attacks.",
        "recommendation": "Enable proper certificate validation and remove bypass callbacks.",
    },
]

_LANGUAGE_RULES = {
    "csharp": [
        {
            "id": "CS-SQLI-001",
            "title": "Potential SQL Injection in .NET",
            "pattern": re.compile(
                r"""(SqlCommand|ExecuteSqlRaw|FromSqlRaw)\s*\(\s*(\$["']|["'][^"']*["']\s*\+)"""
            ),
            "severity": "Critical",
            "category": "security",
            "owasp": "A03: Injection",
            "description": "SQL query appears to be constructed via string concatenation or interpolation.",
            "recommendation": "Use parameterized SqlCommand parameters or EF Core interpolated/parameterized queries.",
        },
        {
            "id": "CS-DESER-001",
            "title": "Insecure Deserialization (BinaryFormatter / TypeNameHandling)",
            "pattern": re.compile(r"(BinaryFormatter|NetDataContractSerializer|TypeNameHandling\.(All|Objects|Auto))"),
            "severity": "Critical",
            "category": "security",
            "owasp": "A08: Software and Data Integrity Failures",
            "description": "Unsafe deserialization can allow remote code execution on untrusted input.",
            "recommendation": "Use System.Text.Json or safe DataContractSerializer without polymorphic type resolution.",
        },
        {
            "id": "CS-CMDI-001",
            "title": "OS Command Execution via Process.Start",
            "pattern": re.compile(r"\bProcess\.Start\s*\("),
            "severity": "High",
            "category": "security",
            "owasp": "A03: Injection",
            "description": "Process.Start can lead to command injection if arguments are derived from user input.",
            "recommendation": "Validate/whitelist arguments and set UseShellExecute = false with ArgumentList.",
        },
        {
            "id": "CS-XSS-001",
            "title": "Potential XSS via Html.Raw",
            "pattern": re.compile(r"\bHtml\.Raw\s*\("),
            "severity": "High",
            "category": "security",
            "owasp": "A03: Injection",
            "description": "Html.Raw renders unencoded HTML and can introduce Cross-Site Scripting (XSS).",
            "recommendation": "Encode untrusted content or sanitize HTML before rendering.",
        },
        {
            "id": "CS-XXE-001",
            "title": "Potential XXE (DtdProcessing.Parse)",
            "pattern": re.compile(r"DtdProcessing\.Parse"),
            "severity": "High",
            "category": "security",
            "owasp": "A05: Security Misconfiguration",
            "description": "Enabling DTD processing in XML parsers can expose the application to XXE attacks.",
            "recommendation": "Set DtdProcessing = DtdProcessing.Prohibit and XmlResolver = null.",
        },
    ],
    "python": [
        {
            "id": "PY-INJ-001",
            "title": "Unsafe Code Execution (eval / exec)",
            "pattern": re.compile(r"\b(eval|exec)\s*\("),
            "severity": "High",
            "category": "security",
            "owasp": "A03: Injection",
            "description": "Dynamic code execution via eval/exec is dangerous if input is untrusted.",
            "recommendation": "Use ast.literal_eval or explicit parsing instead of eval/exec.",
        },
        {
            "id": "PY-DESER-001",
            "title": "Unsafe Deserialization (pickle / yaml.load)",
            "pattern": re.compile(r"(pickle\.loads?\s*\(|yaml\.load\s*\([^)]*\))"),
            "severity": "High",
            "category": "security",
            "owasp": "A08: Software and Data Integrity Failures",
            "description": "pickle.loads or unsafe yaml.load can execute arbitrary code.",
            "recommendation": "Use json or yaml.safe_load instead.",
        },
    ],
    "javascript": [
        {
            "id": "JS-XSS-001",
            "title": "Potential DOM XSS (dangerouslySetInnerHTML / innerHTML)",
            "pattern": re.compile(r"(dangerouslySetInnerHTML|\.innerHTML\s*=)"),
            "severity": "High",
            "category": "security",
            "owasp": "A03: Injection",
            "description": "Direct HTML injection can lead to Cross-Site Scripting (XSS).",
            "recommendation": "Sanitize HTML with DOMPurify or render escaped text.",
        },
        {
            "id": "JS-INJ-001",
            "title": "Unsafe Dynamic Execution (eval / new Function / exec)",
            "pattern": re.compile(r"(\beval\s*\(|\bnew\s+Function\s*\(|child_process\.exec\s*\()"),
            "severity": "Critical",
            "category": "security",
            "owasp": "A03: Injection",
            "description": "Dynamic evaluation or shell execution can lead to RCE/command injection.",
            "recommendation": "Avoid eval/new Function and use execFile/spawn with argument arrays.",
        },
    ],
    "typescript": [
        {
            "id": "TS-XSS-001",
            "title": "Potential DOM XSS (dangerouslySetInnerHTML / innerHTML)",
            "pattern": re.compile(r"(dangerouslySetInnerHTML|\.innerHTML\s*=)"),
            "severity": "High",
            "category": "security",
            "owasp": "A03: Injection",
            "description": "Direct HTML injection can lead to Cross-Site Scripting (XSS).",
            "recommendation": "Sanitize HTML with DOMPurify or render escaped text.",
        },
        {
            "id": "TS-INJ-001",
            "title": "Unsafe Dynamic Execution (eval / new Function / exec)",
            "pattern": re.compile(r"(\beval\s*\(|\bnew\s+Function\s*\(|child_process\.exec\s*\()"),
            "severity": "Critical",
            "category": "security",
            "owasp": "A03: Injection",
            "description": "Dynamic evaluation or shell execution can lead to RCE/command injection.",
            "recommendation": "Avoid eval/new Function and use execFile/spawn with argument arrays.",
        },
    ],
}


def run_pattern_security_checks(repo_path: str, language: str) -> tuple[list[dict], dict]:
    """Run built-in OWASP static pattern checks for the selected language."""
    config = get_language_config(language)
    code_exts = config["code_extensions"]
    rules = _COMMON_RULES + _LANGUAGE_RULES.get(language, [])

    findings: list[dict] = []
    for root, dirs, filenames in os.walk(repo_path):
        dirs[:] = [d for d in dirs if d not in COMMON_IGNORE_DIRS and not d.startswith(".")]
        for filename in filenames:
            if filename.lower().endswith(IGNORED_FILE_SUFFIXES):
                continue
            ext = os.path.splitext(filename)[1].lower()
            if ext not in code_exts:
                continue

            full_path = os.path.join(root, filename)
            rel_path = os.path.relpath(full_path, repo_path).replace("\\", "/")
            try:
                with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
                    for lineno, line in enumerate(f, start=1):
                        for rule in rules:
                            if rule["pattern"].search(line):
                                findings.append(
                                    make_finding(
                                        title=rule["title"],
                                        rule=rule["id"],
                                        file_path=rel_path,
                                        line_number=lineno,
                                        severity=rule["severity"],
                                        category=rule["category"],
                                        owasp_category=rule["owasp"],
                                        description=rule["description"],
                                        recommendation=rule["recommendation"],
                                        tool="security_checks",
                                    )
                                )
            except OSError:
                continue

    return findings, {"status": "ok", "count": len(findings)}
