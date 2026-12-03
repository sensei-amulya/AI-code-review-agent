"""Language-aware Graph-Augmented RAG chunk retrieval with token-budget enforcement."""

from services.embedding_service import generate_query_embedding
from services.faiss_service import load_index, search
from services.graph_builder import get_cross_file_context

MAX_CONTEXT_CHARS = 12000


def retrieve_with_graph_context(
    repo_id: str,
    query: str,
    top_k: int = 6,
    language: str | None = None,
) -> dict:
    """Retrieve FAISS chunks and expand with 1-hop cross-file Knowledge Graph context."""
    index, metadata = load_index(repo_id)
    if index is None or not metadata:
        return {"chunks": [], "cross_file_relationships": [], "related_files": []}

    query_embedding = generate_query_embedding(query)
    candidates = search(
        index=index,
        metadata=metadata,
        query_embedding=query_embedding,
        k=top_k,
        language=language,
    )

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
