"""FAISS vector store management with language and structural metadata."""

import json
import os
import faiss
import numpy as np

from config import INDEX_FOLDER

os.makedirs(INDEX_FOLDER, exist_ok=True)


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
    """Load FAISS index and chunk metadata for a repository."""
    index_path = os.path.join(INDEX_FOLDER, f"{repo_id}.index")
    metadata_path = os.path.join(INDEX_FOLDER, f"{repo_id}.json")

    if not os.path.exists(index_path) or not os.path.exists(metadata_path):
        return None, []

    index = faiss.read_index(index_path)
    with open(metadata_path, "r", encoding="utf-8") as f:
        metadata = json.load(f)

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
    for distance, idx in zip(distances[0], indices[0]):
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
