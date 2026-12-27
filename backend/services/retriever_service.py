"""Language-aware Hybrid Graph-Augmented RAG chunk retrieval with reranking and token-budget enforcement."""

import re

from services.embedding_service import generate_query_embedding
from services.faiss_service import load_index, search
from services.graph_builder import get_cross_file_context

MAX_CONTEXT_CHARS = 12000
MAX_CHUNKS_PER_FILE = 2
_TOKEN_RE = re.compile(r"[A-Za-z_]\w{1,}")


def _hybrid_rerank(
    candidates: list[dict],
    query: str,
    top_k: int,
    priority_files: set[str] | None = None,
) -> list[dict]:
    """Rerank FAISS dense candidates using lexical identifier overlap, symbol priority, and file diversity."""
    if not candidates:
        return []

    query_tokens = {tok.lower() for tok in _TOKEN_RE.findall(query or "") if len(tok) > 2}
    total = max(1, len(candidates))
    scored: list[tuple[float, dict]] = []

    for idx, chunk in enumerate(candidates):
        dense_score = (total - idx) / total
        fpath = str(chunk.get("file_path") or chunk.get("file") or "")
        haystack = " ".join(
            [
                fpath,
                str(chunk.get("function_name") or ""),
                str(chunk.get("class_name") or ""),
                str(chunk.get("content") or "")[:1200],
            ]
        ).lower()
        lexical_hits = sum(1 for tok in query_tokens if tok in haystack) if query_tokens else 0
        lexical_score = min(1.0, lexical_hits / max(1, len(query_tokens))) if query_tokens else 0.0
        symbol_boost = 1.0 if chunk.get("chunk_type") in {"function", "method", "class"} else 0.35
        finding_boost = 0.20 if (priority_files and fpath in priority_files) else 0.0

        combined = 0.50 * dense_score + 0.40 * lexical_score + 0.10 * symbol_boost + finding_boost
        scored.append((combined, chunk))

    scored.sort(key=lambda pair: pair[0], reverse=True)

    # MMR-style file diversity: cap primary chunks per file first, then backfill if needed
    selected: list[dict] = []
    overflow: list[dict] = []
    per_file_counts: dict[str, int] = {}

    for _, chunk in scored:
        fpath = chunk.get("file_path") or chunk.get("file") or "unknown"
        if per_file_counts.get(fpath, 0) < MAX_CHUNKS_PER_FILE:
            selected.append(chunk)
            per_file_counts[fpath] = per_file_counts.get(fpath, 0) + 1
        else:
            overflow.append(chunk)

    return (selected + overflow)[:top_k]


def retrieve_with_graph_context(
    repo_id: str,
    query: str,
    top_k: int = 6,
    language: str | None = None,
    priority_files: set[str] | None = None,
) -> dict:
    """Retrieve FAISS chunks, hybrid-rerank them, and expand with 1-hop cross-file Knowledge Graph context."""
    index, metadata = load_index(repo_id)
    if index is None or not metadata:
        return {"chunks": [], "cross_file_relationships": [], "related_files": []}

    query_embedding = generate_query_embedding(query)
    raw_candidates = search(
        index=index,
        metadata=metadata,
        query_embedding=query_embedding,
        k=max(top_k * 2, 12),
        language=language,
    )
    candidates = _hybrid_rerank(raw_candidates, query=query, top_k=top_k, priority_files=priority_files)

    primary_files = list({c.get("file_path") or c.get("file") for c in candidates if c.get("file_path") or c.get("file")})
    graph_ctx = get_cross_file_context(repo_id, primary_files)
    related_files = set(graph_ctx.get("related_files", []))

    budgeted: list[dict] = []
    seen_keys: set[tuple] = set()
    total_chars = 0

    for chunk in candidates:
        chunk_len = len(chunk.get("content", ""))
        if budgeted and total_chars + chunk_len > MAX_CONTEXT_CHARS:
            break
        key = (chunk.get("file_path") or chunk.get("file"), chunk.get("chunk_id"))
        seen_keys.add(key)
        budgeted.append(chunk)
        total_chars += chunk_len

    # Expand with up to 2 cross-file chunks from graph-connected files within remaining budget
    if related_files and total_chars < MAX_CONTEXT_CHARS:
        added_extra = 0
        for item in metadata:
            fpath = item.get("file_path") or item.get("file")
            key = (fpath, item.get("chunk_id"))
            if fpath in related_files and key not in seen_keys:
                if language and item.get("language") and item.get("language") != language:
                    continue
                item_len = len(item.get("content", ""))
                if total_chars + item_len > MAX_CONTEXT_CHARS:
                    continue
                extra = item.copy()
                extra["graph_expanded"] = True
                budgeted.append(extra)
                seen_keys.add(key)
                total_chars += item_len
                added_extra += 1
                if added_extra >= 2:
                    break

    return {
        "chunks": budgeted,
        "cross_file_relationships": graph_ctx.get("relationships", []),
        "related_files": graph_ctx.get("related_files", []),
    }


def retrieve_chunks(
    repo_id: str,
    query: str,
    top_k: int = 6,
    language: str | None = None,
) -> list[dict]:
    """Retrieve the most relevant code chunks within the LLM context budget."""
    return retrieve_with_graph_context(
        repo_id=repo_id,
        query=query,
        top_k=top_k,
        language=language,
    )["chunks"]
