"""The Curator: LangGraph pipeline behind "Tonight's screening" (onboarding questionnaire -> sectioned recommendations).

START -> onboarding_extraction -> taste_profile_retrieval -> constraint_analysis -> semantic_retrieval -> metadata_enrichment
      -> hard_constraint_validation -> personalization_ranking -> diversity_optimisation -> verification
      -> [too few verified & loops left -> refine -> semantic_retrieval ... (max 2)] | [none -> limitation_response]
      -> generate_recs -> update_session -> END
Every node appends a REAL trace event (what actually ran); the API streams them as they happen. No node sleeps or fakes progress.
The current MOOD and the desired AFTERTASTE are separate variables with separate score components.
"""
from __future__ import annotations
import operator, time, uuid
from typing import Annotated, Any, Literal, Optional, TypedDict
import numpy as np
from langgraph.graph import StateGraph, START, END
from pydantic import BaseModel, Field
from . import config
from .dataset import MovieDB
from .discovery import CONTENT_LIMITS, content_violations, obscurity, novelty
from .dna import (DIMS, DIM_LABELS, FEELING_TAGS, FEELING_TARGET, MOOD_TAGS, MOOD_TARGET, FEELINGS, MOODS, compute_dna, dna_distance, dna_payload,
                  merge_targets, top_dims, weighted_match)
from .llm import LLMClient, LLMError
from .models import LLMResponse
from .store import Store
from .taste import AFTERTASTE_LABELS, build_taste, expected_aftertaste
from .tools import ToolContext, build_tools
from .vectorstore import VectorStore

CONTEXTS = ["solo", "friends", "date", "family", "parents", "background", "marathon"]
CONTEXT_TARGET = {
    "friends": {"humour": (.7, .6), "pacing": (.65, .5)}, "date": {"romance": (.7, .7), "comfort": (.5, .3), "suspense": (.2, .3)},
    "family": {"comfort": (.7, .7), "humour": (.5, .4), "suspense": (.1, .5)}, "parents": {"comfort": (.6, .5), "emotional_intensity": (.4, .3), "pacing": (.35, .3)},
    "background": {"intellectual_complexity": (.1, 1.0), "comfort": (.8, .6), "pacing": (.4, .3)}, "marathon": {"pacing": (.6, .3)},
}
PACING_TARGET = {"slow": .2, "brisk": .85}
WEIGHTS = {"dna_feeling": .28, "dna_mood": .10, "tag_feeling": .12, "tag_mood": .05, "semantic": .15, "context": .06, "taste": .10, "feedback": .07,
           "familiarity": .05, "pacing": .05, "dislike_penalty": -.15, "intensity_over": -.10}
LABELS = {"dna_feeling": "matches the aftertaste you want (DNA)", "dna_mood": "meets your current mood (DNA)", "tag_feeling": "editorial tags for the aftertaste",
          "tag_mood": "editorial tags for your mood", "semantic": "semantic similarity to your brief", "context": "fits tonight's company", "taste": "your taste history",
          "feedback": "your past aftertaste feedback", "familiarity": "familiar-vs-experimental dial", "pacing": "pacing preference",
          "dislike_penalty": "similar to films you disliked", "intensity_over": "above your intensity tolerance"}
SECTIONS = {
    "perfect": ("Your perfect match tonight", "Top of the ranking: best combined fit for your mood, the aftertaste you want and tonight's limits."),
    "comforting": ("Something comforting", "Highest comfort DNA among your well-ranked films."),
    "outside": ("Outside your comfort zone", "Well-ranked films that depart most from your usual decades, genres and language (novelty formula in documentation)."),
    "gem": ("A hidden gem", "Well-ranked films far from the centre of the library in embedding space - a proxy for 'less mainstream'; there is no popularity data."),
    "later": ("Save for another night", "Match your taste and content limits but not tonight's time or intensity limits."),
    "more": ("Also strong tonight", "Next best by ranking after diversity (MMR) selection."),
}

class Answers(BaseModel):
    moods: list[str] = Field(default_factory=list, max_length=4)
    feelings: list[str] = Field(default_factory=list, max_length=3)
    context: Literal["solo", "friends", "date", "family", "parents", "background", "marathon"] = "solo"
    content_limits: list[Literal["family_friendly", "no_graphic_violence", "no_horror_scares", "no_strong_language", "no_sexual_content", "no_heavy_themes"]] = Field(default_factory=list)
    max_runtime: Optional[int] = Field(None, ge=60, le=400)
    pacing: Literal["slow", "balanced", "brisk"] = "balanced"
    intensity_tolerance: int = Field(3, ge=1, le=5)
    novelty: float = Field(0.3, ge=0, le=1)
    surprise: bool = False
    note: str = Field("", max_length=200)

class S(TypedDict, total=False):
    answers: dict; profile_id: str; run_id: str; profile: dict; personalization: bool; mode: str; provider: Any; degraded: list
    taste: dict; hard: dict; pool: dict; loops: int; k: int; slack: int; media: dict; kept: list; deferred: list; dropped: dict
    ranked: list; selected: list; verified: list; checks: dict; response: dict; limitations: list; queries: list
    trace: Annotated[list, operator.add]; visited: Annotated[list, operator.add]

def _cos(a, b):
    na, nb = np.linalg.norm(a), np.linalg.norm(b); return float(np.dot(a, b) / (na * nb)) if na and nb else 0.0
def _aff(c): return float(min(1.0, max(0.0, (c - 0.15) / 0.60)))

class Curator:
    GRAPH_EDGES = [("START", "onboarding_extraction"), ("onboarding_extraction", "taste_profile_retrieval"), ("taste_profile_retrieval", "constraint_analysis"),
                   ("constraint_analysis", "semantic_retrieval"), ("semantic_retrieval", "metadata_enrichment"), ("metadata_enrichment", "hard_constraint_validation"),
                   ("hard_constraint_validation", "personalization_ranking"), ("personalization_ranking", "diversity_optimisation"), ("diversity_optimisation", "verification"),
                   ("verification", "refine"), ("refine", "semantic_retrieval"), ("verification", "limitation_response"), ("verification", "generate_recs"),
                   ("limitation_response", "update_session"), ("generate_recs", "update_session"), ("update_session", "END")]
    NODES = ["onboarding_extraction", "taste_profile_retrieval", "constraint_analysis", "semantic_retrieval", "metadata_enrichment", "hard_constraint_validation",
             "personalization_ranking", "diversity_optimisation", "verification", "refine", "limitation_response", "generate_recs", "update_session"]

    def __init__(self, db: MovieDB, vs: VectorStore, store: Store, media, llm_factory):
        self.db, self.vs, self.store, self.media, self.llm_factory = db, vs, store, media, llm_factory
        self._obs = None; self._cent = None
        self.graph = self._build()

    @property
    def obs(self):
        if self._obs is None: self._obs = obscurity(self.vs)
        return self._obs

    def _ev(self, node, status, summary, t0, tool=None, details=None):
        return dict(node=node, status=status, tool=tool, summary=summary, duration_ms=round((time.perf_counter() - t0) * 1000, 1), details=details or {})

    # ------------------------------------------------------------ nodes
    def onboarding_extraction(self, s: S):
        t0 = time.perf_counter(); a = Answers(**s["answers"]).model_dump()
        a["moods"] = [m for m in a["moods"] if m in MOODS]; a["feelings"] = [f for f in a["feelings"] if f in FEELINGS]
        notes = []
        if not a["feelings"]: notes.append("no desired aftertaste chosen: ranking relies on mood, tags and taste only")
        return dict(answers=a, trace=[self._ev("onboarding_extraction", "ok", f"validated answers: {len(a['moods'])} mood(s), {len(a['feelings'])} desired feeling(s), context={a['context']}", t0,
                                               details=dict(answers=a, notes=notes))], visited=["onboarding_extraction"])

    def taste_profile_retrieval(self, s: S):
        t0 = time.perf_counter(); t = build_taste(self.store, self.db, s["profile_id"], s["personalization"])
        return dict(taste=t, trace=[self._ev("taste_profile_retrieval", "ok",
                    f"loaded taste: {len(t['liked'])} liked, {len(t['disliked'])} disliked, {len(t['watched'])} watched, {t['journal_entries']} journal entries" + ("" if s["personalization"] else " (personalization OFF: ignored)"),
                    t0, tool="sqlite", details=dict(liked=t["liked"][:10], delivered={k: v[:4] for k, v in t["delivered"].items()}))], visited=["taste_profile_retrieval"])

    def constraint_analysis(self, s: S):
        t0 = time.perf_counter(); a = s["answers"]; prefs = s["profile"]["prefs"]; pers = s["personalization"]
        hard = dict(runtime_max=a["max_runtime"], content_limits=a["content_limits"], excluded_genres=prefs.get("excluded_genres", []) if pers else [],
                    exclude_ids=sorted(set(s["taste"]["disliked"]) | (set(s["taste"]["watched"]) if prefs.get("exclude_watched", True) else set())),
                    intensity_tolerance=a["intensity_tolerance"])
        counts = {}
        for name, fn in (("runtime", lambda m: hard["runtime_max"] and (not m.runtime_min or m.runtime_min > hard["runtime_max"])),
                         ("content limits", lambda m: bool(content_violations(m, hard["content_limits"]))),
                         ("excluded genres", lambda m: bool(set(hard["excluded_genres"]) & set(m.genres))),
                         ("watched/disliked", lambda m: m.id in hard["exclude_ids"])):
            counts[name] = sum(1 for m in self.db.movies if fn(m))
        feasible = sum(1 for m in self.db.movies if not content_violations(m, hard["content_limits"]) and not (hard["runtime_max"] and (not m.runtime_min or m.runtime_min > hard["runtime_max"]))
                       and m.id not in hard["exclude_ids"] and not (set(hard["excluded_genres"]) & set(m.genres)))
        return dict(hard=hard, loops=0, k=40, slack=0, trace=[self._ev("constraint_analysis", "ok", f"{feasible} of {len(self.db.movies)} films satisfy all hard constraints", t0,
                    details=dict(hard=hard, removed_by=counts, feasible=feasible))], visited=["constraint_analysis"])

    def _query(self, a):
        words = [w for f in a["feelings"] for w in FEELING_TAGS[f][:2]] + [w for m in a["moods"] for w in MOOD_TAGS[m][:1]]
        return (" ".join(["movie that feels"] + words) + (" " + a["note"] if a["note"] else "")).strip()

    def semantic_retrieval(self, s: S):
        a = s["answers"]; tools = build_tools(ToolContext(self.db, self.vs, self.store, s["profile_id"])); pool = {k: dict(v) for k, v in s.get("pool", {}).items()}
        queries = list(s.get("queries", [])); trace = []; k = s["k"]
        plan = [("search_movies", dict(query=self._query(a), k=k))]
        tags = sorted({t for f in a["feelings"] for t in FEELING_TAGS[f]} | {t for m in a["moods"] for t in MOOD_TAGS[m]})
        if tags: plan.append(("search_by_mood", dict(moods=tags, k=k)))
        for lid in s["taste"]["liked"][:2]: plan.append(("find_similar_movies", dict(movie=lid, k=10)))
        for name, args in plan:
            t0 = time.perf_counter()
            try:
                out = tools[name].invoke(args); hits = [h for h in out.get("hits", []) if self.db.get(h["id"])]
                for h in hits: pool.setdefault(h["id"], dict(via=[]))["via"].append(name)
                queries.append(dict(tool=name, args=args, loop=s.get("loops", 0)))
                trace.append(self._ev("semantic_retrieval", "ok", f"{name} -> {len(hits)} hit(s)", t0, tool=name, details=dict(args=args, top=[h["id"] for h in hits[:5]])))
            except Exception as e:
                trace.append(self._ev("semantic_retrieval", "error", f"{name} failed: {type(e).__name__}", t0, tool=name))
        if s.get("loops", 0) >= 2:   # final widening: every film is a candidate (hard constraints still apply)
            for m in self.db.movies: pool.setdefault(m.id, dict(via=[]))["via"].append("full_library")
        return dict(pool=pool, queries=queries, trace=trace, visited=["semantic_retrieval"])

    def metadata_enrichment(self, s: S):
        t0 = time.perf_counter(); media = {}
        from .media import tmdb_configured, load_snapshot
        if not tmdb_configured() and not load_snapshot()["films"]:
            return dict(media={}, trace=[self._ev("metadata_enrichment", "skipped", "TMDB is not configured, so no posters/trailers/ratings could be attached; stylised fallback cards will be labelled as such", t0, tool="media_service",
                                                  details=dict(configured=False))], visited=["metadata_enrichment"])
        ids = list(s["pool"])[:12]; live = 0
        for i in ids:
            p = self.media.get(self.db.get(i), resolve=(time.perf_counter() - t0) < 10)
            live += p["served_from"] == "live"
            media[i] = dict(state=p["state"], poster=bool(p["poster"]), trailer=bool(p["trailer"]), ratings=len(p["ratings"]), served_from=p["served_from"])
        src = "committed TMDB snapshot, no key" if not tmdb_configured() else f"{live} fetched live, rest cached"
        return dict(media=media, trace=[self._ev("metadata_enrichment", "ok", f"media state for {len(ids)} candidates ({src})", t0, tool="media_service",
                                                 details=dict(resolved=sum(1 for v in media.values() if v["state"] == "resolved")))], visited=["metadata_enrichment"])

    def hard_constraint_validation(self, s: S):
        t0 = time.perf_counter(); h = s["hard"]; tol = h["intensity_tolerance"] + s.get("slack", 0); kept, deferred, dropped = [], [], {}
        for mid in s["pool"]:
            m = self.db.get(mid); why = []
            if mid in h["exclude_ids"]: why.append("watched or disliked")
            if set(h["excluded_genres"]) & set(m.genres): why.append("excluded genre")
            why += content_violations(m, h["content_limits"])
            if why: dropped[mid] = why; continue
            soft = []
            if h["runtime_max"] and (not m.runtime_min or m.runtime_min > h["runtime_max"]): soft.append(f"runtime {m.runtime_min} min over your {h['runtime_max']} min limit")
            if (m.intensity or 3) > tol: soft.append(f"intensity {m.intensity}/5 above your tolerance {h['intensity_tolerance']}")
            (deferred if soft else kept).append(mid)
            if soft: dropped[mid] = soft
        defer = [dict(id=i, reasons=dropped[i]) for i in deferred]
        return dict(kept=kept, deferred=defer, dropped=dropped, trace=[self._ev("hard_constraint_validation", "ok", f"{len(kept)} pass all limits; {len(defer)} fit your taste but not tonight; {len(dropped) - len(defer)} excluded", t0,
                    details=dict(kept=len(kept), deferred=len(defer), excluded=len(dropped) - len(defer)))], visited=["hard_constraint_validation"])

    def _targets(self, a):
        feel = merge_targets([FEELING_TARGET[f] for f in a["feelings"]]); mood = merge_targets([MOOD_TARGET[m] for m in a["moods"]])
        ctx = CONTEXT_TARGET.get(a["context"], {}); pace = {"pacing": (PACING_TARGET[a["pacing"]], 1.0)} if a["pacing"] in PACING_TARGET else {}
        return feel, mood, ctx, pace

    def score(self, mid, s: S, qvec, lo, hi, cos_q):
        a = s["answers"]; m = self.db.get(mid); dna = compute_dna(m); taste = s["taste"]; feel, mood, ctx, pace = self._targets(a)
        v = self.vs.vector_of(mid); c = {}
        c["dna_feeling"] = weighted_match(feel, dna) if feel else 0.5
        c["dna_mood"] = weighted_match(mood, dna) if mood else 0.5
        ft = {t for f in a["feelings"] for t in FEELING_TAGS[f]}; mt = {t for x in a["moods"] for t in MOOD_TAGS[x]}
        c["tag_feeling"] = len(ft & set(m.mood)) / min(len(ft), 3) if ft else 0.0; c["tag_feeling"] = min(1.0, c["tag_feeling"])
        c["tag_mood"] = min(1.0, len(mt & set(m.mood)) / min(len(mt), 3)) if mt else 0.0
        c["semantic"] = (cos_q - lo) / (hi - lo) if hi > lo else 1.0
        c["context"] = weighted_match(ctx, dna) if ctx else 0.5
        liked = taste["liked"]; ga = taste["genre_affinity"]; gmax = max([abs(x) for x in ga.values()] + [1])
        la = max((_aff(_cos(v, self.vs.vector_of(l))) for l in liked if l != mid and self.db.get(l)), default=0.0)
        gs = sum(ga.get(g, 0) for g in m.genres) / (gmax * max(1, len(m.genres)))
        c["taste"] = max(0.0, min(1.0, 0.6 * la + 0.4 * max(0.0, gs))) if taste["personalization"] else 0.0
        fb = []
        for f in a["feelings"]:
            ds = [x for x in taste["delivered"].get(f, []) if x != mid and self.db.get(x)]
            if ds: fb.append(max(max(0.0, 1 - dna_distance(dna, compute_dna(self.db.get(x))) * 3) for x in ds))
        c["feedback"] = sum(fb) / len(fb) if fb else 0.0
        n = a["novelty"]; ne = 0.5 * dna["narrative_experimentation"] + 0.5 * self.obs.get(mid, .5)
        c["familiarity"] = (1 - n) * (1 - self.obs.get(mid, .5)) + n * ne
        c["pacing"] = 1 - abs(dna["pacing"] - pace["pacing"][0]) if pace else 0.5
        c["dislike_penalty"] = max((_aff(_cos(v, self.vs.vector_of(d))) for d in taste["disliked"] if d != mid and self.db.get(d)), default=0.0)
        tol = a["intensity_tolerance"]; c["intensity_over"] = max(0, (m.intensity or 3) - tol) / 4
        parts = {k: dict(value=round(c[k], 4), weight=WEIGHTS[k], contribution=round(c[k] * WEIGHTS[k], 4)) for k in WEIGHTS}
        return dict(id=mid, score=round(sum(p["contribution"] for p in parts.values()), 4), components=parts, dna=dna, cos_query=round(cos_q, 4))

    def personalization_ranking(self, s: S):
        t0 = time.perf_counter(); a = s["answers"]; qvec = self.vs.embedder.encode([self._query(a)])[0]
        ids = s["kept"] + [d["id"] for d in s["deferred"]]
        cos = {i: _cos(qvec, self.vs.vector_of(i)) for i in ids}; vals = list(cos.values()); lo, hi = (min(vals), max(vals)) if vals else (0, 1)
        ranked = sorted((self.score(i, s, qvec, lo, hi, cos[i]) for i in ids), key=lambda x: -x["score"])
        dset = {d["id"] for d in s["deferred"]}
        for r in ranked: r["deferred"] = r["id"] in dset
        return dict(ranked=ranked, trace=[self._ev("personalization_ranking", "ok", f"scored {len(ranked)} films; top: " + ", ".join(self.db.get(r['id']).title for r in ranked if not r['deferred'])[:120], t0,
                    details=dict(weights=WEIGHTS, desired_feelings=a["feelings"], current_moods=a["moods"], note="mood and desired feeling are separate components"))], visited=["personalization_ranking"])

    def diversity_optimisation(self, s: S):
        t0 = time.perf_counter(); a = s["answers"]; pool = [r for r in s["ranked"] if not r["deferred"]]; later = [r for r in s["ranked"] if r["deferred"]]
        tm = [self.db.get(i) for i in s["taste"]["liked"] + s["taste"]["watched"] if self.db.get(i)]
        for r in pool + later: r["novelty"] = novelty(self.db.get(r["id"]), tm, self.db, self.obs)
        sel, used = [], set()
        def take(sec, cands, why):
            for r in cands:
                if r["id"] not in used:
                    r = dict(r); r["section"] = sec; r["criterion"] = why; sel.append(r); used.add(r["id"]); return r
        top = pool[:]
        med = sorted(r["score"] for r in pool)[len(pool) // 2] if pool else 0
        if a["surprise"] and pool:
            take("perfect", sorted(pool[:8], key=lambda r: -(0.5 * r["novelty"]["score"] + 0.5 * r["score"])), "Surprise mode: highest mix of novelty and score among your top 8")
        else:
            take("perfect", top, "highest overall ranking score")
        take("comforting", sorted([r for r in top if r["dna"]["comfort"] >= 0.45], key=lambda r: -(0.6 * r["dna"]["comfort"] + 0.4 * r["score"])), "comfort DNA x ranking score")
        take("outside", sorted([r for r in top if r["score"] >= med], key=lambda r: -r["novelty"]["score"]), "highest novelty among films scoring above the median")
        take("gem", sorted([r for r in top if r["score"] >= med], key=lambda r: -self.obs.get(r["id"], 0)), "highest obscurity proxy among films scoring above the median")
        # MMR for remaining 'more' picks
        rest = [r for r in top if r["id"] not in used]; picked = []
        while rest and len(picked) < 2:
            best = max(rest, key=lambda r: .75 * r["score"] - .25 * max((_cos(self.vs.vector_of(r["id"]), self.vs.vector_of(x["id"])) for x in sel + picked), default=0))
            picked.append(best); rest.remove(best)
        for r in picked: take("more", [r], "MMR (lambda 0.75) after the sectioned picks")
        for r in later[:2]: take("later", [r], "good taste fit but outside tonight's limits: " + "; ".join(s["dropped"].get(r["id"], [])))
        return dict(selected=sel, trace=[self._ev("diversity_optimisation", "ok", f"sections filled: {', '.join(sorted({r['section'] for r in sel}))}", t0,
                    details=dict(sections={r['section']: r['id'] for r in sel}, novelty_formula="0.30 decade + 0.30 genre + 0.20 international + 0.20 obscurity-proxy"))], visited=["diversity_optimisation"])

    # ---- explanation + claims (every claim names the dataset field it relies on, so verification can re-check it)
    def explain(self, r, a, taste):
        m = self.db.get(r["id"]); claims, why, mism = [], [], []; comp = r["components"]
        for f in a["feelings"]:
            sc = weighted_match(FEELING_TARGET[f], r["dna"])
            claims.append(dict(field="dna_match", feeling=f, value=sc)); why.append(f"You want to feel {f}: its editorial DNA fits that at {sc:.0%}.")
        hit = [t for x in a["feelings"] for t in FEELING_TAGS[x] if t in m.mood]
        for t in dict.fromkeys(hit): claims.append(dict(field="mood", value=t))
        if hit: why.append("Editorial mood tags that point to your desired feeling: " + ", ".join(dict.fromkeys(hit)) + ".")
        mh = [t for x in a["moods"] for t in MOOD_TAGS[x] if t in m.mood and t not in hit]
        for t in dict.fromkeys(mh): claims.append(dict(field="mood", value=t))
        if mh: why.append("For how you feel now (" + ", ".join(a["moods"]) + "): tagged " + ", ".join(dict.fromkeys(mh)) + ".")
        if a["max_runtime"] and m.runtime_min and not r["deferred"]:
            claims.append(dict(field="runtime", value=m.runtime_min)); why.append(f"About {m.runtime_min} min (editorial estimate) fits your {a['max_runtime']} min limit.")
        claims.append(dict(field="intensity", value=m.intensity));
        if not r["deferred"]: why.append(f"Intensity {m.intensity}/5 is within your tolerance of {a['intensity_tolerance']}.")
        if a["context"] != "solo" and comp["context"]["value"] > .6: why.append(f"Suits watching {'with ' + a['context'] if a['context'] not in ('background',) else 'in the background'} (DNA fit {comp['context']['value']:.0%}).")
        if comp["feedback"]["value"] > .5:
            for f in a["feelings"]:
                ds = [x for x in taste["delivered"].get(f, []) if self.db.get(x) and x != m.id]
                if ds: why.append(f"Your own journal says {self.db.get(ds[0]).title} left you {f}; this film's DNA is close to it."); claims.append(dict(field="journal", movie=ds[0], feeling=f)); break
        if comp["taste"]["value"] > .4: why.append("Close to films you liked.")
        if not why: why.append("A balanced fit across your answers.")
        # reasons it might not fit
        missing = [x for x in a["feelings"] if not any(t in m.mood for t in FEELING_TAGS[x])]
        if missing: mism.append("Editorial tags don't directly mention: " + ", ".join(missing))
        if r["deferred"]: mism += list(s_ for s_ in [r.get("defer_reason", "")] if s_)
        if m.runtime_min and not m.runtime_verified: mism.append("Runtime is an unverified editorial estimate")
        lv = m.descriptor_levels(); st = [k for k, v in lv.items() if v == "strong" and k != "themes"]
        if st: mism.append("Strong content (editorial, unverified): " + ", ".join(st))
        if "themes" in lv: mism.append("Heavy theme: " + lv["themes"])
        if comp["pacing"]["value"] < .6 and a["pacing"] != "balanced": mism.append(f"Pacing may not be {a['pacing']} enough (DNA pacing {r['dna']['pacing']:.2f})")
        if m.rating is None: pass
        return why, mism, claims

    def verification(self, s: S):
        t0 = time.perf_counter(); a = s["answers"]; ok, bad, checked, passed = [], [], 0, 0
        for r in s["selected"]:
            m = self.db.get(r["id"])
            if m is None: bad.append(dict(id=r["id"], reason="not in knowledge base")); continue
            if r["section"] != "later" and (content_violations(m, a["content_limits"]) or (a["max_runtime"] and (not m.runtime_min or m.runtime_min > a["max_runtime"]))):
                bad.append(dict(id=r["id"], reason="violates a hard constraint on re-check")); continue
            r["dna"] = compute_dna(m); why, mism, claims = self.explain(r, a, s["taste"]); good = []
            for c in claims:
                checked += 1; f = c["field"]
                valid = ((f == "mood" and c["value"] in m.mood) or (f == "runtime" and c["value"] == m.runtime_min) or (f == "intensity" and c["value"] == m.intensity)
                         or (f == "dna_match" and abs(weighted_match(FEELING_TARGET[c["feeling"]], compute_dna(m)) - c["value"]) < 1e-6)
                         or (f == "journal" and any(e["movie_id"] == c["movie"] for e in self.store.journal_list(s["profile_id"]))))
                if valid: passed += 1; good.append(c)
            r["why"], r["mismatch"], r["claims"] = why, mism, good; ok.append(r)
        n_main = sum(1 for r in ok if r["section"] != "later")
        return dict(verified=ok, checks=dict(claims_checked=checked, claims_passed=passed, rejected=bad, main_count=n_main),
                    trace=[self._ev("verification", "ok" if ok else "failed", f"{len(ok)} films verified against the dataset; {passed}/{checked} explanation claims re-checked; {len(bad)} rejected", t0,
                                    details=dict(rejected=bad, claims_checked=checked, claims_passed=passed))], visited=["verification"])

    def route_after_verify(self, s: S):
        n = s["checks"]["main_count"]
        if n < config.MIN_RESULTS and s["loops"] < config.MAX_RETRIEVAL_LOOPS: return "refine"
        return "generate_recs" if s["verified"] else "limitation_response"

    def refine(self, s: S):
        t0 = time.perf_counter(); loops = s["loops"] + 1
        return dict(loops=loops, k=80 if loops == 1 else len(self.db.movies), slack=1 if loops >= 1 else 0, kept=[], deferred=[],
                    trace=[self._ev("refine", "ok", f"loop {loops}/{config.MAX_RETRIEVAL_LOOPS}: fewer than {config.MIN_RESULTS} verified picks; widening retrieval (k={80 if loops == 1 else 'all'}) and allowing +1 intensity with a penalty. Hard limits unchanged.", t0,
                                    details=dict(loop=loops))], visited=["refine"])

    def generate_recs(self, s: S):
        t0 = time.perf_counter(); a = s["answers"]; trace = []; deg = list(s.get("degraded", [])); cards = []
        for r in s["verified"]:
            m = self.db.get(r["id"]); sec = SECTIONS[r["section"]]
            d = m.model_dump(); d["family_friendly"] = m.family_friendly
            cards.append(dict(section=r["section"], section_title=sec[0], section_blurb=sec[1], criterion=r["criterion"], movie=d, dna=dna_payload(m), score=r["score"],
                              why=r["why"], might_not_fit=r["mismatch"], expected_aftertaste=expected_aftertaste(m), deferred=r["deferred"], defer_reasons=s["dropped"].get(r["id"], []) if r["deferred"] else [],
                              novelty=r["novelty"], score_breakdown=[dict(key=k, label=LABELS[k], **v) for k, v in r["components"].items() if v["value"] or k == "semantic"],
                              media=s.get("media", {}).get(r["id"])))
        limitations = ["Runtimes, intensity, mood tags and content descriptors are editorial estimates, not official data.",
                       "Section picks use documented formulas over the dataset only; 'hidden gem' is an embedding-distance proxy, not popularity."]
        if s["loops"]: limitations.append(f"Retrieval was widened {s['loops']} time(s) because too few films satisfied your limits.")
        intro = None; llm = self.llm_factory() if s["mode"] == "live" else None
        names = ", ".join(c["movie"]["title"] for c in cards[:3])
        if llm:
            try:
                r = llm.complete_json("Write a warm 2-sentence curator's note introducing tonight's picks. Mention ONLY titles from the facts. No invented facts. Return {\"intro\": str}.",
                                      f"Moods: {a['moods']}; desired feelings: {a['feelings']}; picks: {[c['movie']['title'] for c in cards]}", LLMResponse)
                stray = [m for m in self.db.find_titles(r.intro) if m.id not in {c['movie']['id'] for c in cards}]
                if stray: deg.append("LLM note mentioned films that were not recommended; template used")
                else: intro = r.intro
                trace.append(self._ev("generate_recs.llm", "ok" if intro else "failed", "LLM curator's note " + ("passed the grounding check" if intro else "rejected by the grounding check"), t0, tool=f"llm:{llm.provider}"))
            except LLMError as e:
                deg.append(f"generate_recs: live call failed ({e}); template used")
        if not intro: intro = f"Tonight, {names} lead your screening - chosen for how you feel now and how you want to feel afterwards."
        label = ("Live AI mode" if s["mode"] == "live" else "Offline demo mode (rule-based; no LLM was called)")
        resp = dict(intro=intro, mode_label=label, recommendations=cards, limitations=limitations)
        trace.append(self._ev("generate_recs", "ok", f"built {len(cards)} explained picks in {len({c['section'] for c in cards})} sections", t0))
        return dict(response=resp, limitations=limitations, degraded=deg, trace=trace, visited=["generate_recs"])

    def limitation_response(self, s: S):
        t0 = time.perf_counter(); h = s["hard"]
        msg = "No film in the library satisfies all of your hard limits (runtime / content limits / watched), so I am not recommending anything rather than guessing."
        resp = dict(intro=msg, mode_label="", recommendations=[], limitations=[msg, "Relax a content limit or raise the runtime cap, then try again."], hard=h)
        return dict(response=resp, limitations=resp["limitations"], trace=[self._ev("limitation_response", "ok", "insufficient evidence after bounded refine loops; explained honestly", t0)], visited=["limitation_response"])

    def update_session(self, s: S):
        t0 = time.perf_counter(); self.store.save_onboarding(s["profile_id"], s["answers"])
        return dict(trace=[self._ev("update_session", "ok", "saved your answers for next time; taste profile only changes when you act (like / journal)", t0, tool="sqlite")], visited=["update_session"])

    def _build(self):
        g = StateGraph(S)
        for n in self.NODES: g.add_node(n, getattr(self, n))
        g.add_edge(START, "onboarding_extraction")
        for a, b in (("onboarding_extraction", "taste_profile_retrieval"), ("taste_profile_retrieval", "constraint_analysis"), ("constraint_analysis", "semantic_retrieval"),
                     ("semantic_retrieval", "metadata_enrichment"), ("metadata_enrichment", "hard_constraint_validation"), ("hard_constraint_validation", "personalization_ranking"),
                     ("personalization_ranking", "diversity_optimisation"), ("diversity_optimisation", "verification"), ("refine", "semantic_retrieval"),
                     ("generate_recs", "update_session"), ("limitation_response", "update_session"), ("update_session", END)):
            g.add_edge(a, b)
        g.add_conditional_edges("verification", self.route_after_verify, ["refine", "generate_recs", "limitation_response"])
        return g.compile()

    def initial(self, profile_id: str, answers: dict, force_offline=False) -> S:
        profile = self.store.get_profile(profile_id)
        if not profile: raise KeyError("unknown profile")
        llm = None if force_offline else self.llm_factory()
        return dict(answers=answers, profile_id=profile_id, run_id="cr_" + uuid.uuid4().hex[:10], profile=profile, personalization=profile["personalization"],
                    mode="live" if llm else "offline", provider=llm.provider if llm else None, degraded=[], trace=[], visited=[], pool={}, queries=[], limitations=[], dropped={})

    def finish(self, init: S, out: dict, total_ms: float) -> dict:
        res = dict(run_id=init["run_id"], total_ms=total_ms, answers=out["answers"], mode=dict(mode=init["mode"], provider=init["provider"], degraded=out.get("degraded", [])),
                   response=out["response"], trace=out["trace"], visited=out["visited"], graph=dict(edges=self.GRAPH_EDGES, nodes=self.NODES),
                   panel=dict(preferences=out["answers"], queries=out.get("queries", []), tools=sorted({q["tool"] for q in out.get("queries", [])}),
                              retrieved=len(out.get("pool", {})), filters=out.get("hard"), excluded=len([1 for v in out.get("dropped", {}).values()]),
                              ranking_weights=WEIGHTS, attempts=out.get("loops", 0) + 1, checks=out.get("checks"), taste=dict(liked=len(out["taste"]["liked"]), journal=out["taste"]["journal_entries"])))
        self.store.kv_put("curate:" + init["run_id"], res)
        return res

    def run(self, profile_id: str, answers: dict, force_offline=False) -> dict:
        init = self.initial(profile_id, answers, force_offline); t0 = time.perf_counter()
        out = self.graph.invoke(init, config={"recursion_limit": config.RECURSION_LIMIT})
        return self.finish(init, out, round((time.perf_counter() - t0) * 1000, 1))

    def stream(self, profile_id: str, answers: dict, force_offline=False):
        """Yields ('node', events) as each LangGraph node actually completes, then ('result', result)."""
        init = self.initial(profile_id, answers, force_offline); t0 = time.perf_counter(); state = dict(init)
        for upd in self.graph.stream(init, config={"recursion_limit": config.RECURSION_LIMIT}, stream_mode="updates"):
            for node, delta in upd.items():
                for k, v in (delta or {}).items():
                    state[k] = (state.get(k, []) + v) if k in ("trace", "visited") else v
                yield "node", dict(node=node, events=(delta or {}).get("trace", []))
        yield "result", self.finish(init, state, round((time.perf_counter() - t0) * 1000, 1))
