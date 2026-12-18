"""FastAPI server for CineMind. Local-only; profile selector is NOT authentication."""
from __future__ import annotations
import os
from contextlib import asynccontextmanager
from typing import Literal, Optional
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from . import config
from .compare import compare_movies
from .llm import detect_provider, MODELS
from .routes_v2 import register
from . import media as media_mod
from .projection import compute_universe
from .services import build_services, Services
from .store import STATES, DEMO_PROFILE

class ChatIn(BaseModel):
    profile_id: str = DEMO_PROFILE
    message: str = Field(min_length=1, max_length=500)
    conversation_id: Optional[str] = Field(None, max_length=40)
    force_offline: bool = False

class StateIn(BaseModel):
    profile_id: str = DEMO_PROFILE
    state: Literal["liked", "disliked", "watched", "watchlist"]
    value: bool = True

class PrefsIn(BaseModel):
    preferred_genres: Optional[list[str]] = Field(None, max_length=12)
    excluded_genres: Optional[list[str]] = Field(None, max_length=12)
    languages: Optional[list[str]] = Field(None, max_length=8)
    runtime_max: Optional[int] = Field(None, ge=30, le=400)
    clear_runtime: bool = False
    exclude_watched: Optional[bool] = None
    exclude_watchlist: Optional[bool] = None
    personalization: Optional[bool] = None

class ProfileIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)

class SettingsIn(BaseModel):
    force_offline: bool

ABOUT = dict(project="CineMind - Intelligent Cinematic Discovery", student="Priyanka Chockalinga Kaviraj", usn="1CR24CS137",
             program="3rd year / 5th sem CSE, Section 5B", institute="CMR Institute of Technology, Bengaluru", subject="Agentic AI", year="AY 2026-2027",
             source="Based on the Movie_RAG_LangGraph workshop notebook (kumarsirish/agentic-rag-workshop)")

def create_app(services: Services | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.svc = services or build_services()
        app.state.force_offline = os.getenv("OFFLINE_MODE") == "1"
        app.state.universe = None
        yield
    app = FastAPI(title="CineMind API", version="2.0", lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])

    def svc() -> Services: return app.state.svc
    def need_profile(pid: str):
        p = svc().store.get_profile(pid)
        if not p: raise HTTPException(404, "unknown profile")
        return p
    def movie_json(m, states=None):
        d = m.model_dump(); d["family_friendly"] = m.family_friendly; d["state"] = (states or {}).get(m.id, {})
        d["poster"] = dict(provider=None, cached=False)
        return d

    @app.get("/api/health")
    def health(): return dict(ok=True, movies=len(svc().db.movies), vectors=svc().vs.count())

    @app.get("/api/status")
    def status():
        s = svc(); prov = detect_provider()
        live = prov is not None and not app.state.force_offline
        return dict(mode="live" if live else "offline", provider=prov, model=MODELS.get(prov) if prov else None, force_offline=app.state.force_offline,
                    label=(f"Live AI mode ({prov})" if live else "Offline demo mode (simulated, rule-based)"),
                    live_note=("Live mode code is unit-tested with a fake provider; it has not been exercised against a real API in development." if live else
                               "No LLM key configured or offline forced: responses are rule-based and clearly labelled simulated."),
                    embedding=dict(name=s.vs.embedder.name, kind=s.vs.embedder.kind, dim=s.vs.embedder.dim, fallback_reason=s.fallback_reason),
                    vector_store=dict(name="ChromaDB (persistent)", collection=s.vs.cname, count=s.vs.count()),
                    dataset=dict(movies=len(s.db.movies), fingerprint=s.db.fingerprint), media=svc().media.status(),
                    ports=dict(ui=3103, api=8103))

    @app.post("/api/settings")
    def settings(b: SettingsIn):
        app.state.force_offline = b.force_offline; return status()

    @app.get("/api/meta")
    def meta():
        d = svc().db; return dict(genres=d.genres, languages=d.languages, moods=d.moods, about=ABOUT)

    # ---- profiles
    @app.get("/api/profiles")
    def profiles(): return svc().store.list_profiles()
    @app.post("/api/profiles")
    def new_profile(b: ProfileIn): return dict(id=svc().store.create_profile(b.name))
    @app.get("/api/profiles/{pid}")
    def profile(pid: str):
        p = need_profile(pid); st = svc().store
        p["counts"] = {s: len(st.ids_with(pid, s)) for s in STATES}; return p
    @app.patch("/api/profiles/{pid}/prefs")
    def set_prefs(pid: str, b: PrefsIn):
        need_profile(pid); st = svc().store; d = b.model_dump(exclude_none=True)
        pers = d.pop("personalization", None); clear = d.pop("clear_runtime", False)
        if clear: d["runtime_max"] = None
        known = set(svc().db.genres)
        for k in ("preferred_genres", "excluded_genres"):
            if k in d: d[k] = [g for g in d[k] if g in known]
        if d: st.set_prefs(pid, d)
        if pers is not None: st.set_personalization(pid, pers)
        return profile(pid)
    @app.post("/api/profiles/{pid}/reset")
    def reset_profile(pid: str):
        need_profile(pid); svc().store.reset_personalization(pid); return profile(pid)
    @app.post("/api/demo/reset")
    def reset_demo():
        svc().store.reset_demo(); return dict(ok=True, message="Synthetic demo profile data cleared (other profiles untouched).")

    # ---- movies
    @app.get("/api/movies")
    def movies(q: str = Query("", max_length=100), genre: str = "", language: str = "", mood: str = "", max_runtime: Optional[int] = None,
               sort: Literal["title", "year", "runtime", "rating"] = "title", profile_id: str = DEMO_PROFILE, limit: int = Query(200, le=500)):
        s = svc(); states = s.store.states(profile_id); out = []
        ql = q.lower().strip()
        for m in s.db.movies:
            if genre and genre not in m.genres: continue
            if language and m.language != language: continue
            if mood and mood not in m.mood: continue
            if max_runtime and (not m.runtime_min or m.runtime_min > max_runtime): continue
            if ql and not (ql in m.title.lower() or any(ql in c.lower() for c in m.cast) or any(ql in t for t in m.tags)): continue
            out.append(m)
        key = {"title": lambda m: m.title, "year": lambda m: -m.year, "runtime": lambda m: m.runtime_min or 999, "rating": lambda m: -(m.rating or 0)}[sort]
        out.sort(key=key)
        return [movie_json(m, states) for m in out[:limit]]

    @app.get("/api/movies/{mid}")
    def movie(mid: str, profile_id: str = DEMO_PROFILE):
        s = svc(); m = s.db.get(mid)
        if not m: raise HTTPException(404, "movie not found")
        states = s.store.states(profile_id)
        sim = [dict(movie=movie_json(s.db.get(i), states), cosine=c) for i, c, _ in s.vs.search_vec(s.vs.vector_of(mid), 7) if i != mid][:6]
        return dict(movie=movie_json(m, states), similar=sim)

    @app.post("/api/movies/{mid}/state")
    def set_state(mid: str, b: StateIn):
        s = svc()
        if not s.db.get(mid): raise HTTPException(404, "movie not found")
        need_profile(b.profile_id); s.store.set_state(b.profile_id, mid, b.state, b.value)
        return dict(ok=True, state=s.store.states(b.profile_id).get(mid, {}))

    @app.get("/api/watchlist")
    def watchlist(profile_id: str = DEMO_PROFILE, kind: Literal["watchlist", "liked", "disliked", "watched"] = "watchlist"):
        s = svc(); states = s.store.states(profile_id)
        return [movie_json(s.db.get(i), states) for i in s.store.ids_with(profile_id, kind) if s.db.get(i)]

    # ---- agent
    @app.post("/api/chat")
    def chat(b: ChatIn):
        need_profile(b.profile_id)
        try:
            return svc().agent.run(b.profile_id, b.message.strip(), b.conversation_id, force_offline=b.force_offline or app.state.force_offline)
        except KeyError: raise HTTPException(404, "unknown profile")
    @app.get("/api/runs")
    def runs(profile_id: str = DEMO_PROFILE): return svc().store.list_runs(profile_id)
    @app.get("/api/runs/{rid}")
    def run(rid: str):
        r = svc().store.get_run(rid)
        if not r: raise HTTPException(404, "run not found")
        return r["result"]
    @app.get("/api/graph")
    def graph():
        from .agent import MovieAgent
        nodes = sorted({n for e in MovieAgent.GRAPH_EDGES for n in e})
        return dict(nodes=nodes, edges=MovieAgent.GRAPH_EDGES, mermaid=svc().agent.graph.get_graph().draw_mermaid())

    @app.get("/api/compare")
    def compare(ids: str = Query(..., max_length=200), profile_id: str = DEMO_PROFILE):
        s = svc(); idl = [i for i in ids.split(",") if i][:3]
        p = need_profile(profile_id)
        try: return compare_movies(idl, s.db, s.vs, p["prefs"], p["personalization"], s.store.states(profile_id))
        except ValueError as e: raise HTTPException(400, str(e))

    @app.get("/api/universe")
    def universe():
        if app.state.universe is None: app.state.universe = compute_universe(svc().db, svc().vs)
        return app.state.universe

    @app.get("/api/poster/{mid}")
    def poster(mid: str):
        raise HTTPException(404, "removed: posters now come from /api/media/{id} (TMDB, key-driven); the UI draws a labelled fallback card otherwise")

    register(app, svc, need_profile)

    dist = config.FRONTEND_DIST
    if dist.exists():
        if (dist / "assets").exists(): app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")
        @app.get("/{path:path}")
        def spa(path: str):
            if path.startswith("api/"): raise HTTPException(404)
            f = (dist / path).resolve()
            if path and f.is_file() and str(f).startswith(str(dist.resolve())): return FileResponse(f)
            return FileResponse(dist / "index.html")
    return app

app = create_app()
