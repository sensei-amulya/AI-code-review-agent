"""Language-aware LLM code review service using Groq."""

import json
import logging
import os
import re
import threading
import time

from dotenv import load_dotenv
from groq import Groq

from rules.rule_service import load_custom_rules
from security.base_scanner import normalize_severity

load_dotenv()
logger = logging.getLogger(__name__)

_api_key = os.getenv("GROQ_API_KEY")
client = Groq(api_key=_api_key, timeout=30.0) if _api_key else None
_THREAD_USAGE = threading.local()

_DEFAULT_MODEL_CANDIDATES = [
    "openai/gpt-oss-120b",
    "qwen/qwen3.8-27b",
    "openai/gpt-oss-20b",
    "llama-3.3-70b-versatile",
]


def _extract_json_payload(raw_text: str) -> dict:
    """Extract JSON object from LLM response, stripping think tags or markdown fences."""
    cleaned = re.sub(r"<think>.*?</think>", "", raw_text, flags=re.DOTALL).strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if match:
            return json.loads(match.group(0))
        raise


def _call_groq_with_fallback(prompt: str) -> str:
    """Try configured GROQ_MODEL or fallback candidates with bounded retry backoff."""
    env_model = os.getenv("GROQ_MODEL")
    candidates = [env_model] + _DEFAULT_MODEL_CANDIDATES if env_model else list(_DEFAULT_MODEL_CANDIDATES)
    last_exc = None

    for model_name in candidates:
        for attempt in range(3):
            try:
                response = client.chat.completions.create(
                    model=model_name,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0,
                )
                usage_obj = getattr(response, "usage", None)
                _THREAD_USAGE.last = {
                    "model": model_name,
                    "prompt_tokens": int(getattr(usage_obj, "prompt_tokens", 0) or 0),
                    "completion_tokens": int(getattr(usage_obj, "completion_tokens", 0) or 0),
                    "total_tokens": int(getattr(usage_obj, "total_tokens", 0) or 0),
                }
                return response.choices[0].message.content or ""
            except Exception as exc:
                last_exc = exc
                err_str = str(exc).lower()
                if "model_not_found" in err_str or "does not exist" in err_str or "404" in err_str:
                    logger.warning("Groq model %s unavailable, trying next candidate.", model_name)
                    break
                is_transient = any(tok in err_str for tok in ("429", "rate limit", "timeout", "502", "503", "504"))
                if is_transient and attempt < 2:
                    delay = 0.5 * (2 ** attempt)
                    logger.warning("Transient Groq error (%s); retrying in %.1fs...", exc, delay)
                    time.sleep(delay)
                    continue
                raise

    raise last_exc or RuntimeError("No available Groq model found.")


def generate_review(
    query: str,
    retrieved_chunks: list[dict],
    language: str = "python",
    frameworks: list[str] | None = None,
    static_findings: list[dict] | None = None,
    dependencies: dict | None = None,
    cross_file_relationships: list[str] | None = None,
) -> dict:
    """Generate a unified AI code review from retrieved RAG chunks and static context."""
    if not retrieved_chunks:
        return {
            "summary": {"critical": 0, "high": 0, "medium": 0, "low": 0, "informational": 0},
            "issues": [],
            "recommendations": [],
            "overall_quality": "Insufficient code context to review.",
        }

    if client is None:
        logger.warning("GROQ_API_KEY is not configured; returning static analysis only.")
        return {
            "summary": {"critical": 0, "high": 0, "medium": 0, "low": 0, "informational": 0},
            "issues": [],
            "recommendations": ["Configure GROQ_API_KEY to enable AI-assisted review."],
            "overall_quality": "AI review skipped (GROQ_API_KEY not configured).",
            "llm_error": "GROQ_API_KEY not configured",
        }

    custom_rules = load_custom_rules()
    rule_text = ""
    if custom_rules:
        rule_text = "\nCustom Organization Rules:\n" + "\n".join(
            f"- [{r['id']}] {r['title']}: {r['description']} (Severity: {r['severity']})"
            for r in custom_rules
        )

    frameworks_str = ", ".join(frameworks) if frameworks else "Standard"
    deps_preview = ", ".join(
        p["name"] for p in (dependencies or {}).get("packages", [])[:20] if p.get("name")
    )
    static_preview = "\n".join(
        f"- [{f.get('severity')}] {f.get('file_path')}:{f.get('line_number') or '-'} "
        f"{f.get('title')} ({f.get('tool')})"
        for f in (static_findings or [])[:15]
    )
    graph_preview = "\n".join(f"- {rel}" for rel in (cross_file_relationships or [])[:20])

    def _format_chunk(c: dict) -> str:
        partial_tag = ""
        if c.get("is_partial"):
            total_lines = c.get("total_file_lines")
            partial_tag = f" of {total_lines} (Partial Excerpt)" if total_lines else " (Partial Excerpt)"
        graph_tag = " | Graph-Expanded Cross-File Context" if c.get("graph_expanded") else ""
        return (
            f"--- Chunk #{c.get('chunk_id')} | File: {c.get('file_path') or c.get('file')} "
            f"| Type: {c.get('chunk_type', 'block')} | Symbol: {c.get('function_name') or c.get('class_name') or 'module'} "
            f"| Lines: {c.get('start_line')}-{c.get('end_line')}{partial_tag}{graph_tag} ---\n{c.get('content', '')}"
        )

    chunks_context = "\n\n".join(_format_chunk(c) for c in retrieved_chunks)

    prompt = f"""You are a Senior Software Security & Code Quality Engineer reviewing a {language.upper()} repository.

Selected Language: {language}
Detected Frameworks: {frameworks_str}
Key Dependencies: {deps_preview or "None detected"}
User Request: {query}

Cross-File Knowledge Graph Relationships:
{graph_preview or "None"}

Confirmed Static Analysis Findings (do not duplicate these verbatim; focus on deeper logic, cross-file, security, bug, performance, and maintainability issues):
{static_preview or "None"}
{rule_text}

Relevant Source Code Chunks:
{chunks_context}

Return ONLY valid JSON (no markdown fences) with this exact structure:
{{
  "overall_quality": "Brief 1-2 sentence assessment",
  "recommendations": ["Actionable high-level recommendation 1", "Recommendation 2"],
  "issues": [
    {{
      "title": "Short issue title",
      "file_path": "exact file path from chunk",
      "line_number": 10,
      "severity": "Critical|High|Medium|Low|Informational",
      "category": "security|bug|performance|quality|maintainability",
      "owasp_category": "e.g. A03: Injection or empty string",
      "description": "Clear explanation grounded in the provided code",
      "recommendation": "Actionable fix guidance",
      "suggested_fix": "Short corrected code snippet if applicable"
    }}
  ]
}}

Rules:
- Only cite file paths and line numbers actually present in the provided chunks.
- Do not fabricate issues or line numbers.
- Each chunk may be a partial excerpt of a larger file (marked Partial Excerpt). Do NOT report missing imports, undefined/undeclared symbols, unused imports, unclosed braces/parentheses, truncated/incomplete code, or missing return/cleanup blocks that may be resolved outside the shown lines.
- Severity must be one of: Critical, High, Medium, Low, Informational.
"""

    _THREAD_USAGE.last = None
    try:
        raw_text = _call_groq_with_fallback(prompt)
        parsed = _extract_json_payload(raw_text)
    except Exception as exc:
        logger.error("LLM review failed: %s", exc)
        return {
            "summary": {"critical": 0, "high": 0, "medium": 0, "low": 0, "informational": 0},
            "issues": [],
            "recommendations": [],
            "overall_quality": "AI review unavailable due to LLM error.",
            "llm_error": str(exc),
        }

    chunk_by_file = {
        (c.get("file_path") or c.get("file")): c for c in retrieved_chunks
    }

    normalized_issues: list[dict] = []
    summary = {"critical": 0, "high": 0, "medium": 0, "low": 0, "informational": 0}

    for item in parsed.get("issues", []):
        sev = normalize_severity(item.get("severity"))
        summary[sev.lower()] = summary.get(sev.lower(), 0) + 1

        fpath = item.get("file_path") or item.get("file") or ""
        matched_chunk = chunk_by_file.get(fpath, retrieved_chunks[0])
        ln = item.get("line_number")
        if not isinstance(ln, int):
            ln = matched_chunk.get("start_line")

        normalized_issues.append(
            {
                "title": item.get("title") or item.get("rule") or "Code Issue",
                "rule": item.get("title") or item.get("rule") or "AI Review",
                "file": fpath,
                "file_path": fpath,
                "line_number": ln,
                "start_line": ln,
                "end_line": matched_chunk.get("end_line", ln),
                "chunk_id": matched_chunk.get("chunk_id"),
                "severity": sev,
                "category": item.get("category", "quality"),
                "owasp_category": item.get("owasp_category", ""),
                "description": item.get("description", ""),
                "recommendation": item.get("recommendation", ""),
                "suggested_fix": item.get("suggested_fix", ""),
                "code": matched_chunk.get("content", ""),
                "source": "ai_review",
            }
        )

    return {
        "summary": summary,
        "issues": normalized_issues,
        "recommendations": parsed.get("recommendations", []),
        "overall_quality": parsed.get("overall_quality", ""),
        "usage": getattr(_THREAD_USAGE, "last", None) or {"model": "", "prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
    }
