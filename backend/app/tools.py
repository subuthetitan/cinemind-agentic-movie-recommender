"""Agent tools. Real LangChain StructuredTools: usable by LLM tool-calling (live mode) and by the deterministic planner (offline).
Each tool is bound to a per-request ToolContext (no global state)."""
from __future__ import annotations
from dataclasses import dataclass
from langchain_core.tools import StructuredTool
from .dataset import MovieDB
from .vectorstore import VectorStore
from .store import Store

@dataclass
class ToolContext:
    db: MovieDB
    vs: VectorStore
    store: Store
    profile_id: str

def _resolve(ctx: ToolContext, ref: str):
    m = ctx.db.get(ref) or ctx.db.find_title(ref)
    return m

def build_tools(ctx: ToolContext) -> dict[str, StructuredTool]:
    db, vs = ctx.db, ctx.vs

    def search_movies(query: str, k: int = 10) -> dict:
        """Semantic (embedding) search over movie plots, themes, moods and cast. Use for free-text requests like 'a hopeful space story'."""
        hits = [dict(id=i, cosine=c, distance=d, via="vector_search") for i, c, d in vs.search(query, k)]
        return dict(query=query, k=k, hits=hits)

    def search_by_genre(genre: str, k: int = 20) -> dict:
        """List movies of a genre (exact metadata match, e.g. 'Animation', 'Sci-Fi')."""
        g = genre.lower()
        hits = [dict(id=m.id, via="metadata:genre") for m in db.movies if g in [x.lower() for x in m.genres]][:k]
        return dict(genre=genre, hits=hits)

    def search_by_actor(actor: str, k: int = 20) -> dict:
        """List movies featuring an actor from the cast metadata."""
        a = actor.lower()
        hits = [dict(id=m.id, via="metadata:cast") for m in db.movies if any(a in c.lower() for c in m.cast)][:k]
        return dict(actor=actor, hits=hits)

    def find_similar_movies(movie: str, k: int = 10) -> dict:
        """Find movies whose embedding is closest to a given movie (id or title). The movie itself is excluded."""
        m = _resolve(ctx, movie)
        if not m: return dict(movie=movie, error="movie not in knowledge base", hits=[])
        raw = vs.search_vec(vs.vector_of(m.id), k + 1)
        hits = [dict(id=i, cosine=c, distance=d, via="vector_similar") for i, c, d in raw if i != m.id][:k]
        return dict(movie=m.id, hits=hits)

    def filter_by_runtime(max_minutes: int = 400, min_minutes: int = 0) -> dict:
        """List movies whose (editorial, unverified) runtime is within [min_minutes, max_minutes]."""
        hits = [dict(id=m.id, via="metadata:runtime") for m in db.movies if m.runtime_min and min_minutes <= m.runtime_min <= max_minutes]
        return dict(max=max_minutes, min=min_minutes, hits=hits)

    def filter_by_language(language: str) -> dict:
        """List movies in an original language such as 'Hindi', 'Korean', 'English'."""
        hits = [dict(id=m.id, via="metadata:language") for m in db.movies if (m.language or "").lower() == language.lower()]
        return dict(language=language, hits=hits)

    def get_movie_details(movie: str) -> dict:
        """Return the full stored record of one movie (id or title)."""
        m = _resolve(ctx, movie)
        return dict(movie=m.model_dump() if m else None, hits=[dict(id=m.id, via="details")] if m else [])

    def search_by_mood(moods: list[str], k: int = 15) -> dict:
        """Find movies tagged with editorial moods (e.g. ['hopeful','uplifting']), ordered by number of matching mood tags then by embedding similarity."""
        ms = {x.lower() for x in moods}
        q = "Mood: " + ", ".join(moods)
        sim = {i: c for i, c, _ in vs.search(q, len(db.movies))}
        scored = [(len(ms & set(m.mood)), sim.get(m.id, 0.0), m.id) for m in db.movies]
        scored = sorted([s for s in scored if s[0] > 0], reverse=True)[:k]
        return dict(moods=moods, hits=[dict(id=i, cosine=round(c, 4), matched_moods=n, via="metadata:mood+vector") for n, c, i in scored])

    def get_watchlist() -> dict:
        """The current profile's watchlist (movie ids)."""
        ids = ctx.store.ids_with(ctx.profile_id, "watchlist")
        return dict(hits=[dict(id=i, via="profile:watchlist") for i in ids if db.get(i)])

    def get_user_preferences() -> dict:
        """The current profile's taste profile: preferred/excluded genres, languages, liked/disliked/watched ids."""
        p = ctx.store.get_profile(ctx.profile_id)
        return dict(personalization=p["personalization"], prefs=p["prefs"],
                    liked=ctx.store.ids_with(ctx.profile_id, "liked"), disliked=ctx.store.ids_with(ctx.profile_id, "disliked"),
                    watched=ctx.store.ids_with(ctx.profile_id, "watched"), hits=[])

    fns = [search_movies, search_by_genre, search_by_actor, find_similar_movies, filter_by_runtime, filter_by_language,
           get_movie_details, search_by_mood, get_watchlist, get_user_preferences]
    return {f.__name__: StructuredTool.from_function(f, name=f.__name__, description=f.__doc__) for f in fns}

def tool_specs(tools: dict) -> list[dict]:
    """Compact JSON description of tools for the live planner prompt."""
    return [dict(name=n, description=t.description, args=list(t.args.keys())) for n, t in tools.items()
            if n not in ("get_watchlist", "get_user_preferences", "get_movie_details")]
