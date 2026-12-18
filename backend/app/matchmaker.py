"""Movie Matchmaker (local multi-viewer): hard-exclusion filter per person, then fairness-aware aggregation.

Per-viewer utility u_p(m) in [0,1]:
    0.55 * DNA match to the viewer's target (current mood + desired feeling; 0.5 if they gave neither)
  + 0.25 * liked-genre overlap (share of the viewer's liked genres the film has; 0 when none given)
  + 0.20 * intensity comfort (1 - |film intensity - viewer's preferred intensity| / 4)
Group score = 0.50 * min_p u_p   (maximin: nobody is left out)
            + 0.35 * mean_p u_p  (overall enjoyment)
            + 0.15 * shared      (fraction of viewers whose liked genres the film touches)
A film is a candidate only if NO viewer hard-excludes it (avoided genre, runtime, intensity cap, content limit, already watched, refused).
This runs on local viewer profiles entered on this device; there is no remote/online multi-user session.
"""
from __future__ import annotations
from typing import Literal, Optional
from pydantic import BaseModel, Field
from .dna import compute_dna, weighted_match, merge_targets, MOOD_TARGET, FEELING_TARGET, DIM_LABELS
from .discovery import content_violations, CONTENT_LIMITS

class Viewer(BaseModel):
    name: str = Field(min_length=1, max_length=30)
    moods: list[str] = Field(default_factory=list, max_length=4)
    feelings: list[str] = Field(default_factory=list, max_length=3)
    liked_genres: list[str] = Field(default_factory=list, max_length=8)
    avoided_genres: list[str] = Field(default_factory=list, max_length=8)
    max_runtime: Optional[int] = Field(None, ge=40, le=400)
    intensity_pref: int = Field(3, ge=1, le=5)
    intensity_max: Optional[int] = Field(None, ge=1, le=5)
    watched: list[str] = Field(default_factory=list, max_length=200)
    refused: list[str] = Field(default_factory=list, max_length=200)
    content_limits: list[Literal["family_friendly", "no_graphic_violence", "no_horror_scares", "no_strong_language", "no_sexual_content", "no_heavy_themes"]] = Field(default_factory=list)

class MatchIn(BaseModel):
    viewers: list[Viewer] = Field(min_length=2, max_length=6)
    k: int = Field(6, ge=1, le=10)

def _target(v: Viewer):
    parts = [MOOD_TARGET[x] for x in v.moods if x in MOOD_TARGET] + [FEELING_TARGET[x] for x in v.feelings if x in FEELING_TARGET]
    return merge_targets(parts)

def hard_exclusions(v: Viewer, m) -> list[str]:
    r = []
    if m.id in v.refused: r.append("you refused this film")
    if m.id in v.watched: r.append("already watched")
    if set(v.avoided_genres) & set(m.genres): r.append("avoided genre " + "/".join(sorted(set(v.avoided_genres) & set(m.genres))))
    if v.max_runtime and (not m.runtime_min or m.runtime_min > v.max_runtime): r.append(f"runtime over {v.max_runtime} min")
    if v.intensity_max and (m.intensity or 3) > v.intensity_max: r.append(f"intensity {m.intensity} above your cap {v.intensity_max}")
    r += content_violations(m, v.content_limits)
    return r

def utility(v: Viewer, m, dna) -> tuple[float, list[str]]:
    t = _target(v)
    dm = weighted_match(t, dna) if t else 0.5
    lg = (len(set(v.liked_genres) & set(m.genres)) / len(set(v.liked_genres))) if v.liked_genres else 0.0
    ic = 1 - abs((m.intensity or 3) - v.intensity_pref) / 4
    u = 0.55 * dm + 0.25 * lg + 0.20 * ic
    why = []
    if t: why.append(f"DNA match to your mood/feeling {dm:.2f}")
    if set(v.liked_genres) & set(m.genres): why.append("liked genre: " + ", ".join(sorted(set(v.liked_genres) & set(m.genres))))
    why.append(f"intensity {m.intensity}/5 vs your preference {v.intensity_pref}/5")
    return round(u, 4), why

def match(db, body: MatchIn) -> dict:
    vs, kept, excluded = body.viewers, [], {}
    names = [v.name for v in vs]
    if len(set(names)) != len(names): raise ValueError("viewer names must be unique")
    veto_counts = {v.name: 0 for v in vs}
    for m in db.movies:
        reasons = {v.name: hard_exclusions(v, m) for v in vs}; bad = {n: r for n, r in reasons.items() if r}
        if bad:
            excluded[m.id] = bad
            for n in bad: veto_counts[n] += 1
            continue
        dna = compute_dna(m); us = {}; whys = {}
        for v in vs: us[v.name], whys[v.name] = utility(v, m, dna)
        vals = list(us.values()); shared = sum(1 for v in vs if v.liked_genres and set(v.liked_genres) & set(m.genres)) / len(vs)
        score = 0.5 * min(vals) + 0.35 * sum(vals) / len(vals) + 0.15 * shared
        low = min(us, key=us.get)
        kept.append(dict(id=m.id, title=m.title, year=m.year, score=round(score, 4), min_utility=round(min(vals), 4), mean_utility=round(sum(vals) / len(vals), 4),
                         shared=round(shared, 2), per_viewer=[dict(name=n, utility=us[n], why=whys[n]) for n in names], most_compromising=low))
    kept.sort(key=lambda x: -x["score"])
    res = dict(results=kept[:body.k], candidates=len(kept), excluded_count=len(excluded), vetoes_by_viewer=veto_counts,
               method="Hard exclusions per viewer -> group score = 0.5*min + 0.35*mean + 0.15*shared-interest (see module docstring). Local profiles only.")
    for r in res["results"]:
        c = next(p for p in r["per_viewer"] if p["name"] == r["most_compromising"])
        r["fairness_note"] = f"{r['most_compromising']} compromises most here (utility {c['utility']:.2f}); the others are at least as happy."
    if not kept:
        worst = max(veto_counts, key=veto_counts.get)
        res["message"] = f"No film satisfies everyone's hard limits. {worst}'s limits remove the most films ({veto_counts[worst]}); relaxing them would help most."
    return res

def tally(votes: dict[str, list[str]], group_scores: dict[str, float]) -> dict:
    """Approval voting: each viewer approves any number of films; most approvals wins, ties broken by the group fairness score."""
    count: dict[str, int] = {}
    for ids in votes.values():
        for i in set(ids): count[i] = count.get(i, 0) + 1
    if not count: return dict(winner=None, counts={}, tie_broken=False)
    top = max(count.values()); leaders = [i for i, c in count.items() if c == top]
    win = max(leaders, key=lambda i: group_scores.get(i, 0))
    return dict(winner=win, counts=count, tie_broken=len(leaders) > 1)
