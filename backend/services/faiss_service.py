"""FAISS vector store management with language and structural metadata."""

from collections import OrderedDict
import json
import os
import threading
import faiss
import numpy as np

from config import INDEX_FOLDER

os.makedirs(INDEX_FOLDER, exist_ok=True)

_INDEX_CACHE: OrderedDict[str, tuple[float, object, list[dict]]] = OrderedDict()
_INDEX_CACHE_LOCK = threading.Lock()
_MAX_INDEX_CACHE = 16


def create_index(embedded_chunks: list[dict], repo_id: str) -> dict | None:
    """Build and save a FAISS index and metadata JSON for one repository."""
    if not embedded_chunks:
        return None

    vectors = np.array(
        [chunk["embedding"] for chunk in embedded_chunks],
        dtype="float32",
    )

    dimension = vectors.shape[1]
    index = faiss.IndexFlatL2(dimension)
    index.add(vectors)

    os.makedirs(INDEX_FOLDER, exist_ok=True)
    index_path = os.path.join(INDEX_FOLDER, f"{repo_id}.index")
    faiss.write_index(index, index_path)

    metadata: list[dict] = []
    for chunk in embedded_chunks:
        entry = {k: v for k, v in chunk.items() if k != "embedding"}
        metadata.append(entry)

    metadata_path = os.path.join(INDEX_FOLDER, f"{repo_id}.json")
    with open(metadata_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    return {
        "index_path": index_path,
        "metadata_path": metadata_path,
        "total_chunks": len(metadata),
    }


def save_repo_metadata(repo_id: str, repo_meta: dict) -> str:
    """Persist repository-level analysis metadata (language, frameworks, static findings)."""
    os.makedirs(INDEX_FOLDER, exist_ok=True)
    meta_path = os.path.join(INDEX_FOLDER, f"{repo_id}.meta.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(repo_meta, f, indent=2)
    return meta_path


def load_repo_metadata(repo_id: str) -> dict | None:
    """Load repository-level analysis metadata if present."""
    meta_path = os.path.join(INDEX_FOLDER, f"{repo_id}.meta.json")
    if not os.path.exists(meta_path):
        return None
    with open(meta_path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_index(repo_id: str):
    """Load FAISS index and chunk metadata for a repository with bounded LRU caching."""
    index_path = os.path.join(INDEX_FOLDER, f"{repo_id}.index")
    metadata_path = os.path.join(INDEX_FOLDER, f"{repo_id}.json")

    if not os.path.exists(index_path) or not os.path.exists(metadata_path):
        return None, []

    mtime = os.path.getmtime(index_path)
    with _INDEX_CACHE_LOCK:
        cached = _INDEX_CACHE.get(repo_id)
        if cached and cached[0] == mtime:
            _INDEX_CACHE.move_to_end(repo_id)
            return cached[1], cached[2]

    index = faiss.read_index(index_path)
    with open(metadata_path, "r", encoding="utf-8") as f:
        metadata = json.load(f)

    with _INDEX_CACHE_LOCK:
        _INDEX_CACHE[repo_id] = (mtime, index, metadata)
        _INDEX_CACHE.move_to_end(repo_id)
        while len(_INDEX_CACHE) > _MAX_INDEX_CACHE:
            _INDEX_CACHE.popitem(last=False)

    return index, metadata


def search(index, metadata: list[dict], query_embedding, k: int = 6, language: str | None = None) -> list[dict]:
    """Search FAISS index with optional language filtering and structural prioritization."""
    if index is None or not metadata:
        return []

    fetch_k = min(len(metadata), max(k * 2, k))
    distances, indices = index.search(
        np.array([query_embedding], dtype="float32"),
        fetch_k,
    )

    results: list[dict] = []
    for distance, idx in zip(distances[0], indices[0], strict=True):
        if idx == -1 or idx >= len(metadata):
            continue

        chunk = metadata[idx].copy()
        if language and chunk.get("language") and chunk.get("language") != language:
            continue

        chunk["score"] = float(distance)
        results.append(chunk)
        if len(results) >= k:
            break

    # Prioritize function/method/class chunks over generic module chunks
    priority_order = {"function": 0, "method": 0, "class": 1, "interface": 1, "module": 2}
    results.sort(key=lambda c: (priority_order.get(c.get("chunk_type", "module"), 2), c["score"]))
    return results
