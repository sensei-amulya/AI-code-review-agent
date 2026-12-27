"""Batch embedding generation using SentenceTransformers."""

from sentence_transformers import SentenceTransformer

print("Loading embedding model...")
model = SentenceTransformer("all-MiniLM-L6-v2", local_files_only=True)
print("loaded")


def generate_embeddings(chunks: list[dict], batch_size: int = 32) -> list[dict]:
    """Generate embeddings for all code chunks using batching."""
    if not chunks:
        return []

    texts = [chunk["content"] for chunk in chunks]
    vectors = model.encode(texts, batch_size=batch_size, convert_to_numpy=True)

    embedded_chunks: list[dict] = []
    for chunk, embedding in zip(chunks, vectors, strict=True):
        item = dict(chunk)
        item["embedding"] = embedding.tolist()
        embedded_chunks.append(item)

    return embedded_chunks


def generate_query_embedding(query: str):
    """Generate embedding for a user query."""
    return model.encode(query, convert_to_numpy=True)
