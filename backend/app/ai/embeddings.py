import hashlib
import logging
import re
from threading import Lock
from typing import Optional

import numpy as np

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_model_lock = Lock()
_st_model = None
_st_load_failed = False


def _get_sentence_transformer():
    global _st_model, _st_load_failed
    if _st_load_failed:
        return None
    if _st_model is not None:
        return _st_model

    with _model_lock:
        if _st_model is not None:
            return _st_model
        if _st_load_failed:
            return None
        try:
            from sentence_transformers import SentenceTransformer

            settings = get_settings()
            logger.info("Loading SentenceTransformer model: %s", settings.EMBEDDING_MODEL)
            _st_model = SentenceTransformer(settings.EMBEDDING_MODEL)
            return _st_model
        except Exception as exc:
            logger.warning(
                "Could not load SentenceTransformer model (%s). Falling back to deterministic local projection.",
                exc,
            )
            _st_load_failed = True
            return None


def _hashing_embed(texts: list[str], dim: int = 384) -> list[list[float]]:
    """Deterministic n-gram semantic hashing fallback when transformer weights are unavailable."""
    vectors: list[list[float]] = []
    for text in texts:
        vec = np.zeros(dim, dtype=np.float32)
        tokens = re.findall(r"[a-z0-9]+", text.lower())
        if not tokens:
            vectors.append(vec.tolist())
            continue
        features = list(tokens) + [f"{tokens[i]}_{tokens[i+1]}" for i in range(len(tokens) - 1)]
        for feat in features:
            digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
            idx = int.from_bytes(digest[:4], "little") % dim
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            vec[idx] += sign
        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec /= norm
        vectors.append(vec.tolist())
    return vectors


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Generate L2-normalized embedding vectors for a batch of texts."""
    if not texts:
        return []
    settings = get_settings()
    if settings.EMBEDDING_PROVIDER == "hashing":
        return _hashing_embed(texts, settings.EMBEDDING_DIMENSION)

    model = _get_sentence_transformer()
    if model is not None:
        try:
            arr = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
            return [[float(x) for x in row] for row in arr]
        except Exception as exc:
            logger.warning("SentenceTransformer encode failed (%s); using fallback.", exc)

    return _hashing_embed(texts, settings.EMBEDDING_DIMENSION)


def embed_query(text: str) -> list[float]:
    """Generate an embedding vector for a single query string."""
    res = embed_texts([text])
    return res[0] if res else [0.0] * get_settings().EMBEDDING_DIMENSION


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    if not vec_a or not vec_b:
        return 0.0
    a = np.asarray(vec_a, dtype=np.float32)
    b = np.asarray(vec_b, dtype=np.float32)
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0.0:
        return 0.0
    return float(np.dot(a, b) / denom)
