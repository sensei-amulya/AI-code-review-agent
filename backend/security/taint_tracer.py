"""Lightweight intra-file and cross-file source-to-sink taint tracer."""

import re

from security.base_scanner import make_finding

_SOURCE_PATTERNS = {
    "python": re.compile(
        r"\b(request\.(args|form|json|get_json|values|data|headers)|input\s*\(|sys\.argv)\b"
    ),
    "javascript": re.compile(
        r"\b(req\.(body|query|params|headers)|window\.location|document\.location|process\.argv)\b"
    ),
    "typescript": re.compile(
        r"\b(req\.(body|query|params|headers)|window\.location|document\.location|process\.argv)\b"
    ),
    "csharp": re.compile(
        r"(\[FromQuery\]|\[FromBody\]|\[FromRoute\]|Request\.(Query|Form|Headers|Body)|Console\.ReadLine)"
    ),
}

_SINK_PATTERNS = {
    "python": re.compile(r"\b(\.execute\s*\(|\.executemany\s*\(|eval\s*\(|exec\s*\(|os\.system\s*\(|subprocess\.\w+\s*\()"),
    "javascript": re.compile(r"(\.query\s*\(|\beval\s*\(|\bnew\s+Function\s*\(|child_process\.exec\s*\(|\binnerHTML\s*=|dangerouslySetInnerHTML)"),
    "typescript": re.compile(r"(\.query\s*\(|\beval\s*\(|\bnew\s+Function\s*\(|child_process\.exec\s*\(|\binnerHTML\s*=|dangerouslySetInnerHTML)"),
    "csharp": re.compile(r"(SqlCommand\s*\(|ExecuteSqlRaw\s*\(|FromSqlRaw\s*\(|Process\.Start\s*\(|Html\.Raw\s*\()"),
}

_SANITIZER_PATTERNS = re.compile(
    r"(shlex\.quote|ast\.literal_eval|DOMPurify\.sanitize|html\.escape|SqlParameter|\?\s*,|%s)",
    re.IGNORECASE,
)


def run_taint_analysis(parsed_files: list[dict], graph: dict | None, language: str) -> list[dict]:
    """Trace tainted user inputs to dangerous sinks intra-file and across 1-hop CALLS edges."""
    src_re = _SOURCE_PATTERNS.get(language)
    sink_re = _SINK_PATTERNS.get(language)
    if not src_re or not sink_re:
        return []

    file_sources: dict[str, tuple[int, str]] = {}
    file_sinks: dict[str, tuple[int, str]] = {}

    for pf in parsed_files:
        fpath = pf["path"]
        lines = (pf.get("content") or "").splitlines()
        for idx, line in enumerate(lines, start=1):
            if fpath not in file_sources:
                m_src = src_re.search(line)
                if m_src:
                    file_sources[fpath] = (idx, m_src.group(0))
            if fpath not in file_sinks:
                m_sink = sink_re.search(line)
                if m_sink and not _SANITIZER_PATTERNS.search(line):
                    file_sinks[fpath] = (idx, m_sink.group(0))

    findings: list[dict] = []
    reported_pairs: set[tuple[str, str]] = set()

    # 1. Intra-file source -> sink
    for fpath, (src_ln, src_tok) in file_sources.items():
        if fpath in file_sinks:
            sink_ln, sink_tok = file_sinks[fpath]
            reported_pairs.add((fpath, fpath))
            f_item = make_finding(
                title=f"Taint Flow: {src_tok} → {sink_tok}",
                rule="TAINT-001",
                file_path=fpath,
                line_number=sink_ln,
                severity="Critical",
                category="security",
                owasp_category="A03: Injection",
                description=(
                    f"Untrusted input `{src_tok}` (line {src_ln}) flows into sink `{sink_tok}` "
                    f"(line {sink_ln}) within `{fpath}` without detected sanitization."
                ),
                recommendation="Validate, sanitize, or parameterize the input before passing it to the sink.",
                tool="taint_tracer",
            )
            f_item["verification_status"] = "verified"
            findings.append(f_item)

    # 2. Cross-file source -> CALLS -> sink
    if graph:
        node_map = {n["id"]: n for n in graph.get("nodes", [])}
        for link in graph.get("links", []):
            if link.get("label") != "CALLS":
                continue
            src_id = link.get("source") if isinstance(link.get("source"), str) else link.get("source", {}).get("id")
            tgt_id = link.get("target") if isinstance(link.get("target"), str) else link.get("target", {}).get("id")
            src_node = node_map.get(src_id, {})
            tgt_node = node_map.get(tgt_id, {})
            caller_file = src_node.get("properties", {}).get("path")
            callee_file = tgt_node.get("properties", {}).get("file")

            if (
                caller_file in file_sources
                and callee_file in file_sinks
                and caller_file != callee_file
                and (caller_file, callee_file) not in reported_pairs
            ):
                reported_pairs.add((caller_file, callee_file))
                src_ln, src_tok = file_sources[caller_file]
                sink_ln, sink_tok = file_sinks[callee_file]
                f_item = make_finding(
                    title=f"Cross-File Taint Flow: {src_tok} → {sink_tok}",
                    rule="TAINT-002",
                    file_path=callee_file,
                    line_number=sink_ln,
                    severity="Critical",
                    category="security",
                    owasp_category="A03: Injection",
                    description=(
                        f"Cross-file data flow: untrusted input `{src_tok}` in `{caller_file}:{src_ln}` "
                        f"reaches sink `{sink_tok}` in `{callee_file}:{sink_ln}` via `{tgt_node.get('label', 'call')}`."
                    ),
                    recommendation="Sanitize or parameterize inputs at the boundary or inside the callee before reaching the sink.",
                    tool="taint_tracer",
                )
                f_item["verification_status"] = "verified"
                findings.append(f_item)

    return findings
