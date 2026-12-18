"""Persistent ChromaDB vector store with idempotent upsert (no duplicates)."""
from __future__ import annotations
import numpy as np, chromadb
from . import config
from .dataset import MovieDB
from .embeddings import Embedder

class VectorStore:
    def __init__(self, db: MovieDB, embedder: Embedder, persist: bool = True):
        self.db, self.embedder = db, embedder
        self.client = chromadb.PersistentClient(path=str(config.CHROMA_DIR)) if persist else chromadb.EphemeralClient()
        # collection is keyed by embedder + dataset fingerprint so a changed dataset/model rebuilds, never mixes vectors
        self.cname = f"movies_{embedder.kind}_{db.fingerprint}"
        self.col = self.client.get_or_create_collection(self.cname, metadata={"hnsw:space": "cosine"})
        self.texts = [m.to_text() for m in db.movies]
        self.vectors = None  # numpy matrix in db order (for MMR, projection)
        self.sync()

    def sync(self):
        existing = set(self.col.get(include=[])["ids"])
        want = [m.id for m in self.db.movies]
        self.vectors = self.embedder.encode(self.texts)
        stale = list(existing - set(want))
        if stale: self.col.delete(ids=stale)
        # upsert is idempotent: same ids overwrite, so repeated start-ups never duplicate
        self.col.upsert(ids=want, embeddings=self.vectors.tolist(), documents=self.texts,
                        metadatas=[{"title": m.title, "year": m.year, "genres": ",".join(m.genres)} for m in self.db.movies])
        self.upserted_new = len(set(want) - existing)

    def count(self): return self.col.count()

    def search_vec(self, vec, k=10) -> list[tuple[str, float, float]]:
        """Returns [(movie_id, cosine_similarity, chroma_distance)] best first."""
        if not np.any(np.asarray(vec)): return []
        r = self.col.query(query_embeddings=[np.asarray(vec).tolist()], n_results=min(k, self.count()))
        out = []
        for mid, dist in zip(r["ids"][0], r["distances"][0]):
            out.append((mid, round(1.0 - float(dist), 4), round(float(dist), 4)))
        return out

    def search(self, query: str, k=10):
        return self.search_vec(self.embedder.encode([query])[0], k)

    def vector_of(self, mid: str) -> np.ndarray: return self.vectors[self.db.index[mid]]
