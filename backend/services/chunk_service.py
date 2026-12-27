"""Language-aware structural code chunking."""

import hashlib

CHUNK_SIZE = 100  # max lines per chunk / sub-chunk
CHUNK_OVERLAP = 20  # overlapping lines for oversized functions or fallback chunks
MAX_CHARS_PER_CHUNK = 3200  # aligned with all-MiniLM-L6-v2 token limits


def chunk_repository(parsed_repository: list[dict], frameworks: list[str] | None = None) -> list[dict]:
    """Create structural code chunks from a parsed repository."""
    chunks: list[dict] = []
    framework_label = ", ".join(frameworks) if frameworks else None
    seen_hashes: set[str] = set()

    for file_data in parsed_repository:
        file_chunks = chunk_file(file_data, framework=framework_label)
        for ch in file_chunks:
            dedup_key = f"{ch['file_path']}:{ch['start_line']}:{ch['end_line']}:{hashlib.sha256(ch['content'].encode('utf-8')).hexdigest()}"
            if dedup_key not in seen_hashes:
                seen_hashes.add(dedup_key)
                chunks.append(ch)

    return chunks


def chunk_file(file_data: dict, framework: str | None = None) -> list[dict]:
    """Split a parsed file into logical function/class/module chunks."""
    content = file_data.get("content", "")
    lines = content.splitlines()
    if not lines:
        return []

    language = file_data.get("language", "unknown")
    file_path = file_data["path"]
    imports = file_data.get("imports", [])
    import_header = _build_import_header(lines, imports)
    symbols = file_data.get("symbols", [])

    # Prefer function/method/interface/type_alias symbols; include small classes whole
    structural_symbols = [
        s for s in symbols if s.get("type") in {"function", "method", "interface", "type_alias"}
    ]
    class_symbols = [s for s in symbols if s.get("type") == "class"]
    for cls in class_symbols:
        cls_len = cls["end_line"] - cls["start_line"] + 1
        # Include class as a chunk if it has no extracted methods or is compact
        has_methods = any(
            s.get("class_name") == cls["name"] and s.get("type") == "method"
            for s in structural_symbols
        )
        if not has_methods or cls_len <= 40:
            structural_symbols.append(cls)

    structural_symbols.sort(key=lambda s: (s["start_line"], s["end_line"]))

    chunks: list[dict] = []
    chunk_id = 1
    covered_lines: set[int] = set()

    for sym in structural_symbols:
        start = max(1, sym["start_line"])
        end = min(len(lines), sym["end_line"])
        if end < start:
            continue

        for ln in range(start, end + 1):
            covered_lines.add(ln)

        sym_lines = lines[start - 1 : end]
        sub_ranges = _split_if_oversized(sym_lines, start)

        for sub_start, sub_end, sub_text in sub_ranges:
            full_text = sub_text
            if import_header and start > 1:
                full_text = f"{import_header}\n\n{sub_text}"

            chunks.append(
                _make_chunk(
                    file_data=file_data,
                    file_path=file_path,
                    language=language,
                    framework=framework,
                    chunk_type=sym.get("type", "block"),
                    function_name=sym["name"] if sym.get("type") in {"function", "method"} else None,
                    class_name=sym.get("class_name"),
                    imports=imports,
                    chunk_id=chunk_id,
                    start_line=sub_start,
                    end_line=sub_end,
                    content=full_text,
                    is_partial=(sub_start > 1 or sub_end < len(lines)),
                    total_file_lines=len(lines),
                )
            )
            chunk_id += 1

    # Fallback: capture module-level code not covered by structural symbols
    uncovered_ranges = _find_uncovered_ranges(len(lines), covered_lines)
    for r_start, r_end in uncovered_ranges:
        block_lines = lines[r_start - 1 : r_end]
        if not any(line.strip() for line in block_lines):
            continue
        for sub_start, sub_end, sub_text in _split_if_oversized(block_lines, r_start):
            chunks.append(
                _make_chunk(
                    file_data=file_data,
                    file_path=file_path,
                    language=language,
                    framework=framework,
                    chunk_type="module",
                    function_name=None,
                    class_name=None,
                    imports=imports,
                    chunk_id=chunk_id,
                    start_line=sub_start,
                    end_line=sub_end,
                    content=sub_text,
                    is_partial=(sub_start > 1 or sub_end < len(lines)),
                    total_file_lines=len(lines),
                )
            )
            chunk_id += 1

    return chunks


def _build_import_header(lines: list[str], imports: list[str]) -> str:
    if not imports:
        return ""
    header_lines = [
        ln for ln in lines[:30] if ln.lstrip().startswith(("import ", "from ", "const ", "export "))
    ]
    return "\n".join(header_lines[:10])


def _split_if_oversized(block_lines: list[str], base_start_line: int) -> list[tuple[int, int, str]]:
    text = "\n".join(block_lines)
    if len(block_lines) <= CHUNK_SIZE and len(text) <= MAX_CHARS_PER_CHUNK:
        return [(base_start_line, base_start_line + len(block_lines) - 1, text)]

    results: list[tuple[int, int, str]] = []
    offset = 0
    total = len(block_lines)

    while offset < total:
        end_offset = offset
        char_count = 0
        while end_offset < total and (end_offset - offset) < CHUNK_SIZE:
            line_len = len(block_lines[end_offset]) + (1 if end_offset > offset else 0)
            if end_offset > offset and char_count + line_len > MAX_CHARS_PER_CHUNK:
                break
            char_count += line_len
            end_offset += 1

        if end_offset == offset:
            end_offset = offset + 1

        sub_text = "\n".join(block_lines[offset:end_offset])
        if len(sub_text) > MAX_CHARS_PER_CHUNK and "\n" not in sub_text:
            sub_text = sub_text[:MAX_CHARS_PER_CHUNK]

        results.append((base_start_line + offset, base_start_line + end_offset - 1, sub_text))
        if end_offset >= total:
            break

        next_offset = max(offset + 1, end_offset - CHUNK_OVERLAP)
        offset = next_offset

    return results


def _find_uncovered_ranges(total_lines: int, covered_lines: set[int]) -> list[tuple[int, int]]:
    ranges: list[tuple[int, int]] = []
    start = None
    for ln in range(1, total_lines + 1):
        if ln not in covered_lines:
            if start is None:
                start = ln
        else:
            if start is not None:
                ranges.append((start, ln - 1))
                start = None
    if start is not None:
        ranges.append((start, total_lines))
    return ranges


def _make_chunk(
    *,
    file_data: dict,
    file_path: str,
    language: str,
    framework: str | None,
    chunk_type: str,
    function_name: str | None,
    class_name: str | None,
    imports: list[str],
    chunk_id: int,
    start_line: int,
    end_line: int,
    content: str,
    is_partial: bool = False,
    total_file_lines: int | None = None,
) -> dict:
    return {
        "file": file_path,
        "file_path": file_path,
        "language": language,
        "framework": framework,
        "chunk_type": chunk_type,
        "function_name": function_name,
        "class_name": class_name,
        "imports": imports,
        "namespace": file_data.get("namespace"),
        "classes": file_data.get("classes", []),
        "chunk_id": chunk_id,
        "start_line": start_line,
        "end_line": end_line,
        "is_partial": is_partial,
        "total_file_lines": total_file_lines,
        "content": content,
    }
