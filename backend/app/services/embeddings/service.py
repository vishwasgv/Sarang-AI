from functools import lru_cache

from app.core.config import get_settings


class EmbeddingError(Exception):
    pass


@lru_cache
def _model():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(get_settings().embedding_model)


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Same model for indexing and querying. Vectors are L2-normalized."""
    if not texts:
        return []
    try:
        vectors = _model().encode(texts, normalize_embeddings=True, show_progress_bar=False)
    except Exception as exc:  # model download or inference failure
        raise EmbeddingError(f"Embedding failed: {exc}") from exc
    expected = get_settings().embedding_dim
    if vectors.shape[1] != expected:
        raise EmbeddingError(f"Model returned {vectors.shape[1]} dimensions, expected {expected}")
    return vectors.tolist()
