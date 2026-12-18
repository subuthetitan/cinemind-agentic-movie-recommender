"""Service container built once at startup (explicit object, not module globals mutated by requests)."""
from __future__ import annotations
from dataclasses import dataclass
from .agent import MovieAgent
from .curator import Curator
from .dataset import MovieDB
from .embeddings import make_embedder
from .llm import get_client
from .media import MediaService
from .store import Store
from .vectorstore import VectorStore

@dataclass
class Services:
    db: MovieDB; vs: VectorStore; store: Store; agent: MovieAgent; fallback_reason: str | None
    llm_factory: object; media: MediaService; curator: Curator

def build_services(store_path=None, persist=True, llm_factory=None, http=None) -> Services:
    db = MovieDB()
    emb, reason = make_embedder([m.to_text() for m in db.movies])
    vs = VectorStore(db, emb, persist=persist)
    store = Store(store_path)
    lf = llm_factory or get_client
    media = MediaService(store, http)
    return Services(db, vs, store, MovieAgent(db, vs, store, lambda: lf()), reason, lf, media, Curator(db, vs, store, media, lambda: lf()))
