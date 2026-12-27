"""RepoAudit-inspired Validator pass to filter fabricated AI findings and verify evidence."""

import ast
import os
import re

from services.file_service import read_file

_SANITIZER_HINTS = {
    "sql": re.compile(r"(\?\s*,|%s|\$\d+|@p\d+|SqlParameter|FromSqlInterpolated|text\s*\()", re.IGNORECASE),
    "cmd": re.compile(r"(shlex\.quote|shell\s*=\s*False|execFile\s*\(|ArgumentList)", re.IGNORECASE),
    "xss": re.compile(r"(DOMPurify\.sanitize|escapeHtml|html\.escape|bleach\.clean)", re.IGNORECASE),
    "yaml": re.compile(r"(yaml\.safe_load|SafeLoader)", re.IGNORECASE),
    "eval": re.compile(r"(ast\.literal_eval|JSON\.parse)", re.IGNORECASE),
}


def validate_ai_findings(repo_path: str | None, ai_issues: list[dict]) -> list[dict]:
    """Validate AI-generated findings against actual repository files, line bounds, and sanitizers."""
    if not ai_issues:
        return []

    validated: list[dict] = []
    file_cache: dict[str, list[str] | None] = {}

    for issue in ai_issues:
        item = dict(issue)
        rel_path = (item.get("file_path") or item.get("file") or "").strip()

        # If repo_path is available, verify the cited file exists and lines are in range
        if repo_path and os.path.isdir(repo_path):
            if rel_path not in file_cache:
                content = read_file(repo_path, rel_path) if rel_path else None
                file_cache[rel_path] = content.splitlines() if content is not None else None

            lines = file_cache.get(rel_path)
            if lines is None:
                # Drop hallucinated file paths that do not exist in the repository
                continue

            total_lines = len(lines)
            ln = item.get("line_number") or item.get("start_line") or 1
            if not isinstance(ln, int) or ln < 1:
                ln = 1
            if ln > total_lines:
                ln = total_lines
            item["line_number"] = ln
            item["start_line"] = ln

            ctx_start = max(1, ln - 5)
            ctx_end = min(total_lines, ln + 5)
            window_text = "\n".join(lines[ctx_start - 1 : ctx_end])

            if not item.get("code"):
                item["code"] = "\n".join(
                    f"{'>' if idx == ln else ' '} {idx:4d} | {lines[idx - 1]}"
                    for idx in range(ctx_start, ctx_end + 1)
                )

            if _is_chunk_artifact_false_positive(item, rel_path, lines, ln):
                continue

            item["verification_status"] = _classify_verification(item, window_text)
        else:
            item["verification_status"] = "potential"

        validated.append(item)

    return validated


def _classify_verification(issue: dict, window_text: str) -> str:
    """Classify an AI finding as 'verified' or 'potential' based on sanitizer presence."""
    title_desc = f"{issue.get('title', '')} {issue.get('description', '')}".lower()
    if "sql" in title_desc and _SANITIZER_HINTS["sql"].search(window_text):
        return "potential"
    if ("command" in title_desc or "subprocess" in title_desc) and _SANITIZER_HINTS["cmd"].search(window_text):
        return "potential"
    if "xss" in title_desc and _SANITIZER_HINTS["xss"].search(window_text):
        return "potential"
    if "yaml" in title_desc and _SANITIZER_HINTS["yaml"].search(window_text):
        return "potential"
    if "eval" in title_desc and _SANITIZER_HINTS["eval"].search(window_text):
        return "potential"
    return "verified"


_SYNTAX_ARTIFACT_RE = re.compile(
    r"(syntax error|unclosed|unterminated|unexpected eof|missing closing|truncated|incomplete (?:block|function|file|statement)|missing brace|missing parenthes)",
    re.IGNORECASE,
)
_UNUSED_IMPORT_RE = re.compile(r"(unused import|imported but unused|import.*never used)", re.IGNORECASE)
_UNDEFINED_SYMBOL_RE = re.compile(
    r"(undefined|not defined|undeclared|missing import|not imported|cannot find name)",
    re.IGNORECASE,
)


def _delimiters_balanced(text: str) -> bool:
    """Quickly check if (), {}, [] are balanced across a file outside basic string literals."""
    stack: list[str] = []
    pairs = {")": "(", "}": "{", "]": "["}
    in_quote: str | None = None
    escaped = False
    for ch in text:
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_quote:
            escaped = True
            continue
        if ch in ("'", '"', "`"):
            if in_quote == ch:
                in_quote = None
            elif in_quote is None:
                in_quote = ch
            continue
        if in_quote:
            continue
        if ch in ("(", "{", "["):
            stack.append(ch)
        elif ch in pairs:
            if not stack or stack[-1] != pairs[ch]:
                return False
            stack.pop()
    return not stack


def _is_chunk_artifact_false_positive(issue: dict, rel_path: str, lines: list[str], ln: int) -> bool:
    """Return True if an AI finding is disproved by inspecting the complete file on disk."""
    title_desc = f"{issue.get('title', '')} {issue.get('description', '')}"
    full_text = "\n".join(lines)

    # 1. Claimed syntax / truncation / unclosed-block errors when the full file is valid
    if _SYNTAX_ARTIFACT_RE.search(title_desc):
        if rel_path.endswith(".py"):
            try:
                ast.parse(full_text)
                return True
            except SyntaxError:
                return False
        if _delimiters_balanced(full_text):
            return True

    # 2. Claimed unused import when the imported identifier is actually used elsewhere in the full file
    if _UNUSED_IMPORT_RE.search(title_desc):
        cited_line = lines[ln - 1] if 1 <= ln <= len(lines) else ""
        candidates = re.findall(r"[`'\"](\w+)[`'\"]", title_desc)
        if not candidates and cited_line:
            candidates = re.findall(r"\b(?:import|from)\s+([A-Za-z_]\w*)", cited_line)
            if "import " in cited_line:
                tail = cited_line.split("import ", 1)[1]
                candidates.extend(re.findall(r"\b([A-Za-z_]\w*)\b", tail))
        for sym in set(candidates):
            if len(sym) < 2 or sym in {"import", "from", "as"}:
                continue
            non_import_text = "\n".join(
                line for idx, line in enumerate(lines, start=1) if idx != ln and not line.lstrip().startswith(("import ", "from "))
            )
            if re.search(rf"\b{re.escape(sym)}\b", non_import_text):
                return True

    # 3. Claimed undefined / undeclared / missing import when the symbol is defined in the full file
    if _UNDEFINED_SYMBOL_RE.search(title_desc):
        candidates = re.findall(r"[`'\"](\w+)[`'\"]", title_desc)
        for sym in set(candidates):
            if len(sym) < 2:
                continue
            def_pattern = re.compile(
                rf"(?:\b(?:def|class|function|const|let|var|async\s+function|import|from)\b[^\n]*\b{re.escape(sym)}\b|^\s*{re.escape(sym)}\s*=)",
                re.MULTILINE,
            )
            if def_pattern.search(full_text):
                return True

    return False
