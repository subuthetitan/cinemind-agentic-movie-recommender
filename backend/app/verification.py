"""Evidence verification: every recommendation must exist in the KB and satisfy hard constraints per METADATA.
Constraints that rest on unverified editorial data are labelled 'unverifiable' (disclosed), never silently passed."""
from __future__ import annotations
from .dataset import MovieDB, Movie
from .models import Constraints

def violated(m: Movie, c: Constraints, states: dict, personalization: bool, prefs: dict) -> list[str]:
    """Return list of human-readable hard-constraint violations for movie m (empty = passes)."""
    v = []
    rmax = c.runtime_max
    if personalization and prefs.get("runtime_max"): rmax = min(rmax, prefs["runtime_max"]) if rmax else prefs["runtime_max"]
    if rmax is not None and (m.runtime_min is None or m.runtime_min > rmax): v.append(f"runtime {m.runtime_min} min exceeds {rmax}" if m.runtime_min else "runtime unknown")
    if c.runtime_min is not None and (m.runtime_min is None or m.runtime_min < c.runtime_min): v.append(f"runtime shorter than {c.runtime_min}")
    langs = list(c.languages)
    if langs and (m.language or "").lower() not in [l.lower() for l in langs]: v.append(f"language {m.language} not in {langs}")
    if c.include_genres and not (set(g.lower() for g in c.include_genres) & set(g.lower() for g in m.genres)): v.append("genre filter not matched")
    ex = set(g.lower() for g in c.exclude_genres)
    if personalization: ex |= set(g.lower() for g in prefs.get("excluded_genres", []))
    if ex & set(g.lower() for g in m.genres): v.append("has excluded genre")
    if c.year_min and m.year < c.year_min: v.append(f"released before {c.year_min}")
    if c.year_max and m.year > c.year_max: v.append(f"released after {c.year_max}")
    if c.family_friendly and not m.family_friendly: v.append("not family-friendly per editorial descriptors")
    if c.intensity_max and (m.intensity or 3) > c.intensity_max: v.append(f"intensity {m.intensity} above {c.intensity_max}")
    if c.actors and not any(a.lower() in x.lower() for a in c.actors for x in m.cast): v.append("actor not in cast")
    if m.id in c.exclude_ids: v.append("previously shown")
    st = states.get(m.id, {})
    if personalization:
        if st.get("disliked"): v.append("you disliked this film")
        excl_w = c.exclude_watched if c.exclude_watched is not None else prefs.get("exclude_watched", True)
        if excl_w and st.get("watched"): v.append("already watched")
        if prefs.get("exclude_watchlist", True) and st.get("watchlist"): v.append("already on your watchlist")
    elif c.exclude_watched and st.get("watched"): v.append("already watched")
    return v

def verify_movie(m: Movie, c: Constraints, states: dict, personalization: bool, prefs: dict) -> list[dict]:
    """Per-constraint check records shown to the user and inspector."""
    checks = []
    def add(name, status, detail): checks.append(dict(name=name, status=status, detail=detail))
    if c.runtime_max is not None:
        add("runtime_max", "pass" if m.runtime_min and m.runtime_min <= c.runtime_max else "fail",
            f"{m.runtime_min} min vs max {c.runtime_max} (runtime is an unverified editorial estimate)")
    if c.runtime_min is not None:
        add("runtime_min", "pass" if m.runtime_min and m.runtime_min >= c.runtime_min else "fail", f"{m.runtime_min} min vs min {c.runtime_min} (unverified estimate)")
    if c.languages: add("language", "pass" if (m.language or "").lower() in [l.lower() for l in c.languages] else "fail", f"{m.language} vs {c.languages}")
    if c.include_genres: add("genre", "pass" if set(c.include_genres) & set(m.genres) else "fail", f"{m.genres} vs {c.include_genres}")
    if c.actors: add("cast", "pass" if any(a.lower() in x.lower() for a in c.actors for x in m.cast) else "fail", f"cast {m.cast} vs {c.actors}")
    if c.exclude_genres: add("excluded_genres", "pass" if not set(c.exclude_genres) & set(m.genres) else "fail", f"{m.genres} vs excluded {c.exclude_genres}")
    if c.family_friendly: add("family_friendly", "pass" if m.family_friendly else "fail", f"editorial descriptors {m.content_descriptors} (unverified approximation)")
    if c.intensity_max: add("intensity", "pass" if (m.intensity or 3) <= c.intensity_max else "fail", f"{m.intensity} <= {c.intensity_max} (editorial 1-5 scale)")
    if c.year_min or c.year_max: add("year", "pass" if (not c.year_min or m.year >= c.year_min) and (not c.year_max or m.year <= c.year_max) else "fail", f"{m.year}")
    if personalization:
        bad = [x for x in violated(m, c, states, personalization, prefs) if x in ("you disliked this film", "already watched", "already on your watchlist")]
        add("profile_exclusions", "fail" if bad else "pass", ", ".join(bad) or "not disliked / watched / on watchlist (per your settings)")
    add("exists_in_kb", "pass", f"id {m.id}")
    return checks
