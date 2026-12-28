"""Language-aware LLM code review service using Groq."""

import json
import logging
import os
import re
import threading
import time

from dotenv import load_dotenv
from groq import Groq
import httpx

from rules.rule_service import load_custom_rules
from security.base_scanner import normalize_severity

load_dotenv()
logger = logging.getLogger(__name__)

_api_key = os.getenv("GROQ_API_KEY")
client = Groq(api_key=_api_key, timeout=25.0) if _api_key else None
_THREAD_USAGE = threading.local()

_DEFAULT_MODEL_CANDIDATES = [
    "llama-3.3-70b-versatile",
    "openai/gpt-oss-20b",
    "llama-3.1-8b-instant",
    "openai/gpt-oss-120b",
]
_DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
_DEFAULT_OPENAI_MODEL = "gpt-4o-mini"
_DEFAULT_OPENROUTER_MODEL = "meta-llama/llama-3.3-70b-instruct"
_LLM_MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "2048"))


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
    """Try configured GROQ_MODEL or fast fallback candidates with JSON mode and bounded retries."""
    if client is None:
        raise RuntimeError("GROQ_API_KEY not configured")
    env_model = os.getenv("GROQ_MODEL")
    candidates = [env_model] + _DEFAULT_MODEL_CANDIDATES if env_model else list(_DEFAULT_MODEL_CANDIDATES)
    last_exc = None

    for model_name in candidates:
        for attempt in range(3):
            try:
                kwargs = {
                    "model": model_name,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0,
                    "max_tokens": _LLM_MAX_TOKENS,
                    "response_format": {"type": "json_object"},
                }
                try:
                    response = client.chat.completions.create(**kwargs)
                except Exception as fmt_exc:
                    if "response_format" in str(fmt_exc).lower():
                        kwargs.pop("response_format", None)
                        response = client.chat.completions.create(**kwargs)
                    else:
                        raise

                usage_obj = getattr(response, "usage", None)
                _THREAD_USAGE.last = {
                    "provider": "groq",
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


def _call_gemini(prompt: str) -> str:
    """Call Google Gemini via google-genai with JSON response mode."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY not configured")
    from google import genai
    from google.genai import types

    model_name = os.getenv("GEMINI_MODEL") or _DEFAULT_GEMINI_MODEL
    g_client = genai.Client(api_key=api_key)
    response = g_client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0,
            max_output_tokens=_LLM_MAX_TOKENS,
            response_mime_type="application/json",
        ),
    )
    meta = getattr(response, "usage_metadata", None)
    prompt_toks = int(getattr(meta, "prompt_token_count", 0) or 0)
    comp_toks = int(getattr(meta, "candidates_token_count", 0) or 0)
    total_toks = int(getattr(meta, "total_token_count", 0) or (prompt_toks + comp_toks))
    _THREAD_USAGE.last = {
        "provider": "gemini",
        "model": model_name,
        "prompt_tokens": prompt_toks,
        "completion_tokens": comp_toks,
        "total_tokens": total_toks,
    }
    return getattr(response, "text", None) or ""


def _call_openai_compat(prompt: str, provider: str) -> str:
    """Call OpenAI or OpenRouter chat completions endpoint via httpx."""
    if provider == "openrouter":
        api_key = os.getenv("OPENROUTER_API_KEY")
        base_url = "https://openrouter.ai/api/v1/chat/completions"
        model_name = os.getenv("OPENROUTER_MODEL") or _DEFAULT_OPENROUTER_MODEL
    else:
        api_key = os.getenv("OPENAI_API_KEY")
        base_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1/chat/completions")
        model_name = os.getenv("OPENAI_MODEL") or _DEFAULT_OPENAI_MODEL

    if not api_key:
        raise RuntimeError(f"{provider.upper()}_API_KEY not configured")

    res = httpx.post(
        base_url,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={
            "model": model_name,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0,
            "max_tokens": _LLM_MAX_TOKENS,
            "response_format": {"type": "json_object"},
        },
        timeout=25.0,
    )
    res.raise_for_status()
    payload = res.json()
    usage = payload.get("usage") or {}
    _THREAD_USAGE.last = {
        "provider": provider,
        "model": model_name,
        "prompt_tokens": int(usage.get("prompt_tokens", 0) or 0),
        "completion_tokens": int(usage.get("completion_tokens", 0) or 0),
        "total_tokens": int(usage.get("total_tokens", 0) or 0),
    }
    return payload["choices"][0]["message"]["content"] or ""


def get_configured_providers() -> list[str]:
    """Return list of configured LLM providers in priority order."""
    available: list[str] = []
    if client is not None or os.getenv("GROQ_API_KEY"):
        available.append("groq")
    if os.getenv("GEMINI_API_KEY"):
        available.append("gemini")
    if os.getenv("OPENAI_API_KEY"):
        available.append("openai")
    if os.getenv("OPENROUTER_API_KEY"):
        available.append("openrouter")

    preferred = (os.getenv("LLM_PROVIDER") or "auto").strip().lower()
    if preferred != "auto" and preferred in available:
        return [preferred] + [p for p in available if p != preferred]
    return available


def _call_llm_with_provider_fallback(prompt: str) -> str:
    """Route LLM request across configured providers with automatic failover."""
    providers = get_configured_providers()
    if not providers:
        raise RuntimeError("No LLM API key configured (GROQ_API_KEY, GEMINI_API_KEY, OPENAI_API_KEY, or OPENROUTER_API_KEY).")

    last_exc = None
    for provider in providers:
        try:
            if provider == "groq":
                return _call_groq_with_fallback(prompt)
            if provider == "gemini":
                return _call_gemini(prompt)
            return _call_openai_compat(prompt, provider)
        except Exception as exc:
            last_exc = exc
            logger.warning("LLM provider '%s' failed (%s); trying next provider if available.", provider, exc)

    raise last_exc or RuntimeError("All configured LLM providers failed.")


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

    if not get_configured_providers():
        logger.warning("No LLM API key configured; returning static analysis only.")
        return {
            "summary": {"critical": 0, "high": 0, "medium": 0, "low": 0, "informational": 0},
            "issues": [],
            "recommendations": ["Configure GROQ_API_KEY, GEMINI_API_KEY, or OPENAI_API_KEY to enable AI-assisted review."],
            "overall_quality": "AI review skipped (no LLM API key configured).",
            "llm_error": "No LLM API key configured",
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
        raw_text = _call_llm_with_provider_fallback(prompt)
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
