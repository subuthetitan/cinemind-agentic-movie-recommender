"""Embedding generation. Neural model (all-MiniLM-L6-v2) with transparent TF-IDF fallback."""
from __future__ import annotations
import logging
import numpy as np
from . import config

log = logging.getLogger("cinemind.embed")

class Embedder:
    name: str; dim: int; kind: str
    def encode(self, texts: list[str]) -> np.ndarray: raise NotImplementedError

class MiniLMEmbedder(Embedder):
    kind = "neural"
    def __init__(self):
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(config.EMBEDDING_MODEL)
        self.name = config.EMBEDDING_MODEL
        self.dim = self.model.get_sentence_embedding_dimension()
    def encode(self, texts):
        return np.asarray(self.model.encode(texts, normalize_embeddings=True, show_progress_bar=False), dtype=np.float32)

class TfidfEmbedder(Embedder):
    """Fallback: fitted on the corpus; vectors are L2-normalised sparse->dense TF-IDF."""
    kind = "tfidf"
    def __init__(self, corpus: list[str]):
        from sklearn.feature_extraction.text import TfidfVectorizer
        self.vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True, min_df=1)
        self.vec.fit(corpus)
        self.name = "tfidf-fallback"; self.dim = len(self.vec.vocabulary_)
    def encode(self, texts):
        return self.vec.transform(texts).toarray().astype(np.float32)

def make_embedder(corpus: list[str]) -> tuple[Embedder, str | None]:
    """Returns (embedder, fallback_reason). Never silently falls back: reason is surfaced in /api/status."""
    if config.FORCE_TFIDF:
        return TfidfEmbedder(corpus), "CINEMIND_FORCE_TFIDF=1"
    try:
        return MiniLMEmbedder(), None
    except Exception as e:  # download impossible, missing libs...
        log.warning("neural embedder unavailable (%s); using TF-IDF fallback", e)
        return TfidfEmbedder(corpus), f"{type(e).__name__}: {str(e)[:120]}"
