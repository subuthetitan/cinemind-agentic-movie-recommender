"""Dataset management: load + validate the movie knowledge base."""
from __future__ import annotations
import hashlib, json
from typing import Optional
from pydantic import BaseModel, Field
from .config import MOVIES_JSON

class Poster(BaseModel):
    provider: Optional[str] = None
    url: Optional[str] = None

class Movie(BaseModel):
    id: str
    title: str
    year: int
    genres: list[str]
    cast: list[str]
    synopsis: str
    language: Optional[str] = None
    runtime_min: Optional[int] = None
    runtime_verified: bool = False
    runtime_source: Optional[str] = None
    rating: Optional[float] = None
    rating_source: Optional[str] = None
    tags: list[str] = Field(default_factory=list)
    mood: list[str] = Field(default_factory=list)
    intensity: Optional[int] = None
    intensity_source: Optional[str] = None
    content_descriptors: list[str] = Field(default_factory=list)
    content_descriptors_source: Optional[str] = None
    review_demo: Optional[str] = None
    source: str = ""
    poster: Poster = Field(default_factory=Poster)

    def descriptor_levels(self) -> dict[str, str]:
        d = {}
        for p in self.content_descriptors:
            if ":" in p:
                k, v = p.split(":", 1); d[k.strip()] = v.strip()
        return d

    @property
    def family_friendly(self) -> bool:
        lv = self.descriptor_levels()
        ok = {"none", "mild"}
        return all(lv.get(k, "none") in ok for k in ("violence", "scary", "language", "sexual")) and "themes" not in lv \
            and (self.intensity or 3) <= 3

    def to_text(self) -> str:
        """Everything searchable about a movie as one string (same idea as notebook's movie_to_text)."""
        parts = [f"{self.title} ({self.year})", "Genre: " + ", ".join(self.genres),
                 "Mood: " + ", ".join(self.mood), "Themes: " + ", ".join(self.tags),
                 "Cast: " + ", ".join(self.cast), "Plot: " + self.synopsis]
        if self.review_demo: parts.append("Review: " + self.review_demo)
        return " | ".join(parts)

class MovieDB:
    def __init__(self, path=MOVIES_JSON):
        raw = json.loads(path.read_text(encoding="utf-8"))
        self.movies = [Movie(**r) for r in raw]
        self.by_id = {m.id: m for m in self.movies}
        assert len(self.by_id) == len(self.movies), "duplicate movie ids"
        self.index = {m.id: i for i, m in enumerate(self.movies)}
        self.fingerprint = hashlib.sha1(path.read_bytes()).hexdigest()[:12]
        self.genres = sorted({g for m in self.movies for g in m.genres})
        self.languages = sorted({m.language for m in self.movies if m.language})
        self.moods = sorted({x for m in self.movies for x in m.mood})
    def get(self, mid: str) -> Optional[Movie]: return self.by_id.get(mid)
    def find_title(self, text: str) -> Optional[Movie]:
        """Longest title mentioned in text (case-insensitive), else None."""
        t = text.lower().replace("’", "'")
        best = None
        for m in self.movies:
            names = {m.title.lower(), m.title.lower().split(":")[0]}
            for n in names:
                if len(n) >= 3 and _contains_word(t, n) and (best is None or len(n) > best[0]):
                    best = (len(n), m)
        return best[1] if best else None
    def find_titles(self, text: str) -> list[Movie]:
        t = text.lower().replace("’", "'"); found = []
        for m in sorted(self.movies, key=lambda x: -len(x.title)):
            n = m.title.lower()
            if _contains_word(t, n):
                t = t.replace(n, " "); found.append(m)
            elif ":" in n and _contains_word(t, n.split(":")[0]) and len(n.split(":")[0]) > 5:
                t = t.replace(n.split(":")[0], " "); found.append(m)
        return found

def _contains_word(text: str, needle: str) -> bool:
    import re
    return re.search(r"(?<![a-z0-9])" + re.escape(needle) + r"(?![a-z0-9])", text) is not None
