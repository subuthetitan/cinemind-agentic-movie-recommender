"""CineMind 2.0 API: curator (SSE), media, DNA, journal/aftertaste, matchmaker, showdown, mystery, anti-algorithm, double feature, constellation."""
from __future__ import annotations
import json, os, uuid
from collections import Counter
from datetime import date
from typing import Literal, Optional
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from . import config
from .curator import Answers, CONTEXTS, SECTIONS
from .discovery import CONTENT_LIMITS, PRESETS, anti_algorithm, double_features, mystery_clues, obscurity, content_violations, novelty
from .dna import DIM_LABELS, DIMS, FEELINGS, MOODS, FEELING_TAGS, compute_dna, dna_payload, cosine, dna_distance, DNA_LABEL
from .matchmaker import MatchIn, match, tally
from .store import DEMO_PROFILE
from .taste import AFTERTASTE, AFTERTASTE_LABELS, build_taste, expected_aftertaste, interpret

MOOD_LABELS = {"happy": "Happy", "exhausted": "Exhausted", "nostalgic": "Nostalgic", "lonely": "Lonely", "adventurous": "Adventurous", "romantic": "Romantic", "curious": "Curious",
               "stressed": "Stressed", "need comfort": "I need comfort", "ready to be emotionally destroyed": "Ready to be emotionally destroyed", "something weird": "Something weird"}
FEELING_LABELS = {f: f.replace("-", " ").capitalize() for f in FEELINGS}

class JournalIn(BaseModel):
    profile_id: str = DEMO_PROFILE
    movie_id: str
    watched_on: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    rating: Optional[int] = Field(None, ge=1, le=5)
    feelings: list[Literal["comforted", "hopeful", "thoughtful", "devastated", "energized", "inspired", "unsettled", "nostalgic", "amazed", "relaxed"]] = Field(default_factory=list, max_length=10)
    note: str = Field("", max_length=500)
    reflection: str = Field("", max_length=2000)
    collections: list[str] = Field(default_factory=list, max_length=8)

class CurateIn(BaseModel):
    profile_id: str = DEMO_PROFILE
    answers: Answers
    force_offline: bool = False

class AntiIn(BaseModel):
    profile_id: str = DEMO_PROFILE
    max_runtime: Optional[int] = Field(None, ge=60, le=400)
    content_limits: list[str] = Field(default_factory=list, max_length=6)
    k: int = Field(5, ge=1, le=10)

class DoubleIn(BaseModel):
    preset: Literal["comfort", "psychological", "nostalgic", "scifi", "date", "international"] = "comfort"
    budget_min: int = Field(260, ge=120, le=500)
    content_limits: list[str] = Field(default_factory=list, max_length=6)
    profile_id: str = DEMO_PROFILE

class TallyIn(BaseModel):
    votes: dict[str, list[str]]
    group_scores: dict[str, float] = Field(default_factory=dict)

class MysteryIn(BaseModel):
    profile_id: str = DEMO_PROFILE
    max_runtime: Optional[int] = Field(None, ge=60, le=400)
    content_limits: list[str] = Field(default_factory=list, max_length=6)
    reject_ids: list[str] = Field(default_factory=list, max_length=50)

def register(app: FastAPI, svc, need_profile):
    def S(): return svc()
    def movie_or_404(mid):
        m = S().db.get(mid)
        if not m: raise HTTPException(404, "movie not found")
        return m
    def card(m, with_media=True, resolve=False):
        d = m.model_dump(); d["family_friendly"] = m.family_friendly
        out = dict(movie=d, dna=dna_payload(m), expected_aftertaste=expected_aftertaste(m))
        if with_media: out["media"] = S().media.get(m, resolve=resolve)
        return out
    def limits_ok(ls):
        bad = [l for l in ls if l not in CONTENT_LIMITS]
        if bad: raise HTTPException(422, f"unknown content limit {bad}")

    # ------------------------------------------------------------ options / onboarding
    @app.get("/api/onboarding/options")
    def options():
        return dict(moods=[dict(id=m, label=MOOD_LABELS[m]) for m in MOODS], feelings=[dict(id=f, label=FEELING_LABELS[f]) for f in FEELINGS], contexts=CONTEXTS,
                    content_limits=[dict(id=k, label=v) for k, v in CONTENT_LIMITS.items()], aftertaste=[dict(id=a, label=AFTERTASTE_LABELS[a]) for a in AFTERTASTE],
                    sections={k: dict(title=v[0], blurb=v[1]) for k, v in SECTIONS.items()}, presets={k: v["label"] for k, v in PRESETS.items()}, dna=dict(dims=DIMS, labels=DIM_LABELS, label=DNA_LABEL))

    @app.get("/api/profiles/{pid}/onboarding")
    def get_onboarding(pid: str):
        need_profile(pid); return dict(answers=S().store.get_onboarding(pid))

    # ------------------------------------------------------------ curator
    def _mode(b): return b.force_offline or app.state.force_offline

    @app.post("/api/curate")
    def curate(b: CurateIn):
        need_profile(b.profile_id)
        return S().curator.run(b.profile_id, b.answers.model_dump(), force_offline=_mode(b))

    @app.post("/api/curate/stream")
    def curate_stream(b: CurateIn):
        need_profile(b.profile_id)
        def gen():
            try:
                for kind, payload in S().curator.stream(b.profile_id, b.answers.model_dump(), force_offline=_mode(b)):
                    yield f"event: {kind}\ndata: {json.dumps(payload)}\n\n"
            except Exception as e:  # surfaced to the UI, never swallowed
                yield f"event: error\ndata: {json.dumps(dict(message=f'{type(e).__name__}: {str(e)[:200]}'))}\n\n"
        return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    @app.get("/api/curate/{run_id}")
    def curate_get(run_id: str):
        r = S().store.kv_get("curate:" + run_id)
        if not r: raise HTTPException(404, "run not found")
        return r

    # ------------------------------------------------------------ media
    @app.get("/api/media/status")
    def media_status(): return S().media.status()

    @app.get("/api/media/batch")
    def media_batch(ids: str = Query(..., max_length=2000)):
        out = {}
        for i in [x for x in ids.split(",") if x][:120]:
            m = S().db.get(i)
            if m: p = S().media.get(m, resolve=False); out[i] = dict(state=p["state"], poster=p["poster"], served_from=p["served_from"])
        return out

    @app.get("/api/media/{mid}")
    def media_one(mid: str, resolve: bool = True):
        return S().media.get(movie_or_404(mid), resolve=resolve)

    # ------------------------------------------------------------ DNA
    @app.get("/api/dna")
    def dna_many(ids: str = Query(..., max_length=300)):
        ms = [movie_or_404(i) for i in ids.split(",") if i][:4]
        ds = [compute_dna(m) for m in ms]
        pairs = [dict(a=ms[i].id, b=ms[j].id, cosine=round(cosine(ds[i], ds[j]), 4), distance=round(dna_distance(ds[i], ds[j]), 4),
                      biggest_gap=max(DIMS, key=lambda d: abs(ds[i][d] - ds[j][d]))) for i in range(len(ms)) for j in range(i + 1, len(ms))]
        return dict(films=[dict(id=m.id, title=m.title, **dna_payload(m)) for m in ms], pairs=pairs)

    # ------------------------------------------------------------ journal + aftertaste
    @app.post("/api/journal")
    def journal_add(b: JournalIn):
        need_profile(b.profile_id); m = movie_or_404(b.movie_id)
        jid = S().store.journal_add(b.profile_id, b.movie_id, b.watched_on or date.today().isoformat(), b.rating, b.feelings, b.note, b.reflection, b.collections)
        return dict(id=jid, aftertaste=interpret(m, b.feelings, "offline, rule-based"))

    @app.get("/api/journal")
    def journal_list(profile_id: str = DEMO_PROFILE):
        need_profile(profile_id); out = []
        for e in S().store.journal_list(profile_id):
            m = S().db.get(e["movie_id"])
            if m: out.append(dict(e, title=m.title, year=m.year, genres=m.genres, dna_color=dna_payload(m)["color"], aftertaste=interpret(m, e["feelings"], "offline, rule-based")))
        return out

    @app.delete("/api/journal/{jid}")
    def journal_del(jid: int, profile_id: str = DEMO_PROFILE):
        need_profile(profile_id); S().store.journal_delete(profile_id, jid); return dict(ok=True)

    @app.get("/api/journal/summary")
    def journal_summary(profile_id: str = DEMO_PROFILE, year: Optional[int] = None):
        need_profile(profile_id); db = S().db; es = [e for e in S().store.journal_list(profile_id) if db.get(e["movie_id"])]
        year = year or date.today().year; ys = [e for e in es if e["watched_on"].startswith(str(year))]
        by_month = Counter(e["watched_on"][:7] for e in es); fe = Counter(f for e in ys for f in e["feelings"]); gen = Counter(g for e in ys for g in db.get(e["movie_id"]).genres)
        evo = {}
        for mth in sorted({e["watched_on"][:7] for e in es}):
            ds = [compute_dna(db.get(e["movie_id"])) for e in es if e["watched_on"].startswith(mth)]
            evo[mth] = {d: round(sum(x[d] for x in ds) / len(ds), 3) for d in DIMS}
        rated = [e for e in ys if e["rating"]]
        return dict(year=year, total=len(ys), by_month=dict(by_month), top_feelings=fe.most_common(5), top_genres=gen.most_common(5), taste_evolution=evo,
                    avg_rating=round(sum(e["rating"] for e in rated) / len(rated), 2) if rated else None,
                    minutes=sum(db.get(e["movie_id"]).runtime_min or 0 for e in ys), calendar={e["watched_on"]: e["movie_id"] for e in es})

    @app.get("/api/aftertaste/{mid}")
    def aftertaste(mid: str, profile_id: str = DEMO_PROFILE):
        m = movie_or_404(mid); es = S().store.journal_list(profile_id, mid)
        return dict(editorial_estimate=expected_aftertaste(m), editorial_label="Editorial estimate (from mood tags)", entries=[dict(e, **interpret(m, e["feelings"], "offline, rule-based")) for e in es])

    # ------------------------------------------------------------ group features
    @app.post("/api/matchmaker")
    def matchmaker(b: MatchIn):
        try: res = match(S().db, b)
        except ValueError as e: raise HTTPException(422, str(e))
        res["films"] = {r["id"]: card(S().db.get(r["id"]), resolve=False) for r in res["results"]}
        return res

    @app.post("/api/matchmaker/tally")
    def matchmaker_tally(b: TallyIn): return tally(b.votes, b.group_scores)

    @app.get("/api/showdown")
    def showdown(ids: str = Query(..., max_length=200), resolve: bool = True):
        idl = [i for i in ids.split(",") if i]
        if not 2 <= len(idl) <= 3: raise HTTPException(422, "pick two or three films")
        films = [card(movie_or_404(i), resolve=resolve) for i in idl]
        ds = [compute_dna(S().db.get(i)) for i in idl]
        pr = min(((i, j) for i in range(len(idl)) for j in range(i + 1, len(idl))), key=lambda p: dna_distance(ds[p[0]], ds[p[1]]))
        return dict(films=films, closest_pair=[idl[pr[0]], idl[pr[1]]])

    # ------------------------------------------------------------ mystery
    @app.post("/api/mystery")
    def mystery_start(b: MysteryIn):
        need_profile(b.profile_id); limits_ok(b.content_limits); s = S()
        taste = build_taste(s.store, s.db, b.profile_id, s.store.get_profile(b.profile_id)["personalization"]); skip = set(b.reject_ids) | set(taste["watched"]) | set(taste["disliked"])
        pool = [m for m in s.db.movies if m.id not in skip and not content_violations(m, b.content_limits) and not (b.max_runtime and (not m.runtime_min or m.runtime_min > b.max_runtime))]
        if not pool: raise HTTPException(409, "No mystery film satisfies your limits")
        # deterministic-per-session but unpredictable: seeded by a fresh uuid
        import random
        m = random.Random(uuid.uuid4().int).choice(pool); mid_ = "my_" + uuid.uuid4().hex[:10]
        s.store.mystery_new(mid_, b.profile_id, m.id)
        clues = mystery_clues(m, has_real_poster=bool(s.media.get(m, resolve=False)["poster"]))
        return dict(id=mid_, total_clues=len(clues), clue=clues[0], index=0)

    def _my(mid_):
        r = S().store.mystery_get(mid_)
        if not r: raise HTTPException(404, "mystery not found")
        return r

    @app.get("/api/mystery/{mid_}/clue/{n}")
    def mystery_clue(mid_: str, n: int):
        r = _my(mid_); m = S().db.get(r["movie_id"]); clues = mystery_clues(m, has_real_poster=bool(S().media.get(m, resolve=False)["poster"]))
        if not 0 <= n < len(clues): raise HTTPException(404, "no such clue")
        c = clues[n]
        if c["kind"] == "poster_blur": c["poster"] = S().media.get(m, resolve=False)["poster"]
        return dict(index=n, total_clues=len(clues), clue=c)

    @app.post("/api/mystery/{mid_}/reveal")
    def mystery_reveal(mid_: str):
        r = _my(mid_); S().store.mystery_update(mid_, status="revealed")
        return card(S().db.get(r["movie_id"]), resolve=True)

    # ------------------------------------------------------------ anti-algorithm / double feature
    @app.post("/api/anti-algorithm")
    def anti(b: AntiIn):
        p = need_profile(b.profile_id); limits_ok(b.content_limits); s = S()
        taste = build_taste(s.store, s.db, b.profile_id, p["personalization"])
        pool, fit = [], {}
        for m in s.db.movies:
            if content_violations(m, b.content_limits) or (b.max_runtime and (not m.runtime_min or m.runtime_min > b.max_runtime)): continue
            pool.append(m.id); fit[m.id] = 0.5 + 0.1 * (m.intensity or 3) / 5   # neutral base fit: this mode ignores the mood questionnaire by design
        res = anti_algorithm(s.db, s.vs, taste, pool, fit, k=b.k)
        return dict(results=[dict(r, **card(s.db.get(r["id"]), resolve=False)) for r in res], formula="final = 0.65 * novelty + 0.35 * base_fit; novelty = 0.30 decade + 0.30 genre + 0.20 international + 0.20 obscurity-proxy",
                    note="Base fit is deliberately flat here so novelty drives the choice; hard limits (runtime, content, watched/disliked) are still respected.")

    @app.post("/api/double-feature")
    def double(b: DoubleIn):
        need_profile(b.profile_id); limits_ok(b.content_limits); s = S()
        taste = build_taste(s.store, s.db, b.profile_id, s.store.get_profile(b.profile_id)["personalization"])
        res = double_features(s.db, b.preset, b.budget_min, exclude=taste["watched"] + taste["disliked"], limits=b.content_limits)
        for p in res["pairs"]: p["films"] = [card(s.db.get(p["first"]), resolve=False), card(s.db.get(p["second"]), resolve=False)]
        return res

    # ------------------------------------------------------------ constellation
    @app.get("/api/constellation")
    def constellation(profile_id: str = DEMO_PROFILE):
        from .projection import compute_universe
        p = need_profile(profile_id); s = S()
        if getattr(app.state, "universe", None) is None: app.state.universe = compute_universe(s.db, s.vs)
        u = app.state.universe; taste = build_taste(s.store, s.db, profile_id, p["personalization"]); mine = set(taste["liked"]) | set(taste["watched"])
        cl = {c["id"]: c for c in u["clusters"]}; touched = Counter(n["cluster"] for n in u["nodes"] if n["id"] in mine); size = Counter(n["cluster"] for n in u["nodes"])
        under = [dict(id=c, label=cl[c]["label"], size=size[c], explored=touched.get(c, 0), examples=[n["title"] for n in u["nodes"] if n["cluster"] == c][:3])
                 for c in sorted(cl, key=lambda c: touched.get(c, 0) / size[c]) if touched.get(c, 0) / size[c] < 0.1][:3]
        nodes = [dict(n, mine=n["id"] in mine) for n in u["nodes"]]
        return dict(u, nodes=nodes, underexplored=under, explored_count=len(mine),
                    note="Positions come from a t-SNE projection of the stored embeddings (approximate). 'Underexplored' = clusters where you have liked/watched fewer than 10% of the films.")
