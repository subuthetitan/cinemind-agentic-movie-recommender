"""Hybrid reranking. Output is a RANKING SCORE (a weighted sum of documented components) - NOT a probability or predicted rating.

score = sum_i weight_i * component_i   (each component in [0,1]; penalties have negative weight)
Then MMR (Maximal Marginal Relevance, lambda=0.75) picks the final list so near-duplicates do not fill every slot.
"""
from __future__ import annotations
import numpy as np
from .dataset import MovieDB
from .vectorstore import VectorStore

WEIGHTS = {
    "semantic": 0.50,        # pool-min-max-normalised cosine similarity to query (40%) and anchor movie(s) (60%) when anchors exist
    "mood": 0.18,            # fraction of requested soft moods the movie's editorial mood tags contain
    "actor": 0.15,           # requested actor present in cast
    "anchor_genre": 0.07,    # Jaccard genre overlap with the 'like <movie>' anchor(s)
    "profile_genre": 0.08,   # overlap with the profile's preferred genres (personalization only)
    "like_affinity": 0.10,   # similarity to movies the profile liked (personalization only)
    "novelty": 0.04,         # dissimilarity to already-watched films (personalization only)
    "avoid_mood": -0.10,     # movie carries a mood the user asked to avoid
    "dislike_penalty": -0.15,# similarity to movies the profile disliked (personalization only)
}
MMR_LAMBDA = 0.75
COMPONENT_LABELS = {"semantic": "semantic similarity", "mood": "mood match", "actor": "actor match", "anchor_genre": "genre overlap with anchor",
                    "profile_genre": "preferred genre", "like_affinity": "similar to liked films", "novelty": "novelty vs watched",
                    "avoid_mood": "avoided mood present", "dislike_penalty": "similar to disliked films"}

def _cos(vs: VectorStore, a, b) -> float:
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    return float(np.dot(a, b) / (na * nb)) if na and nb else 0.0

def _affinity(c: float) -> float:   # map cosine ~[0.15,0.75] to [0,1]
    return float(min(1.0, max(0.0, (c - 0.15) / 0.60)))

def rank(candidate_ids: list[str], intent, vs: VectorStore, db: MovieDB, profile: dict | None, states: dict, personalization: bool, k: int):
    qvec = vs.embedder.encode([intent.semantic_query or intent.raw_query])[0]
    anchor_vecs = [vs.vector_of(a) for a in intent.anchors if a in db.index]
    prefs = (profile or {}).get("prefs", {})
    liked = [i for i, s in states.items() if s["liked"]] if personalization else []
    disliked = [i for i, s in states.items() if s["disliked"]] if personalization else []
    watched = [i for i, s in states.items() if s["watched"]] if personalization else []
    raw = {}
    for mid in candidate_ids:
        v = vs.vector_of(mid)
        cq = _cos(vs, qvec, v)
        ca = float(np.mean([_cos(vs, av, v) for av in anchor_vecs])) if anchor_vecs else None
        raw[mid] = (cq, ca, cq if ca is None else 0.4 * cq + 0.6 * ca)
    vals = [r[2] for r in raw.values()]
    lo, hi = (min(vals), max(vals)) if vals else (0, 1)
    items = []
    for mid in candidate_ids:
        m = db.get(mid); v = vs.vector_of(mid); cq, ca, comb = raw[mid]
        comp = {"semantic": (comb - lo) / (hi - lo) if hi > lo else 1.0}
        soft = set(intent.soft_moods)
        comp["mood"] = len(soft & set(m.mood)) / len(soft) if soft else 0.0
        comp["actor"] = 1.0 if intent.actors and any(a.lower() in c.lower() for a in intent.actors for c in m.cast) else 0.0
        if intent.anchors:
            js = []
            for a in intent.anchors:
                am = db.get(a)
                if am: js.append(len(set(am.genres) & set(m.genres)) / len(set(am.genres) | set(m.genres)))
            comp["anchor_genre"] = float(np.mean(js)) if js else 0.0
        else: comp["anchor_genre"] = 0.0
        comp["avoid_mood"] = len(set(intent.avoid_moods) & set(m.mood)) / len(intent.avoid_moods) if intent.avoid_moods else 0.0
        pg = set(prefs.get("preferred_genres", [])) if personalization else set()
        comp["profile_genre"] = len(pg & set(m.genres)) / len(pg) if pg else 0.0
        comp["like_affinity"] = max((_affinity(_cos(vs, v, vs.vector_of(l))) for l in liked if l != mid), default=0.0)
        comp["dislike_penalty"] = max((_affinity(_cos(vs, v, vs.vector_of(d))) for d in disliked if d != mid), default=0.0)
        comp["novelty"] = (1.0 - max(_affinity(_cos(vs, v, vs.vector_of(w))) for w in watched if w != mid)) if [w for w in watched if w != mid] else 0.0
        parts = {n: dict(value=round(comp[n], 4), weight=WEIGHTS[n], contribution=round(comp[n] * WEIGHTS[n], 4)) for n in WEIGHTS}
        score = round(sum(p["contribution"] for p in parts.values()), 4)
        items.append(dict(id=mid, score=score, components=parts, cos_query=round(cq, 4), cos_anchor=None if ca is None else round(ca, 4)))
    items.sort(key=lambda x: -x["score"])
    # MMR selection (diversity)
    selected, pool = [], list(items)
    top = max((i["score"] for i in items), default=1.0) or 1.0
    while pool and len(selected) < k:
        best, best_val, best_red = None, -9, 0.0
        for it in pool:
            red = max((_cos(vs, vs.vector_of(it["id"]), vs.vector_of(s["id"])) for s in selected), default=0.0)
            val = MMR_LAMBDA * (it["score"] / top) - (1 - MMR_LAMBDA) * red
            if val > best_val: best, best_val, best_red = it, val, red
        best["mmr"] = dict(redundancy=round(best_red, 4), mmr_value=round(best_val, 4), lambda_=MMR_LAMBDA, position=len(selected) + 1)
        selected.append(best); pool.remove(best)
    return selected, items
