"""Compare 2-3 movies: metadata side by side, shared/distinct themes, embedding similarity and fit to the user's profile."""
from __future__ import annotations
import numpy as np

def compare_movies(ids, db, vs, prefs=None, personalization=False, states=None):
    ms = [db.get(i) for i in ids if db.get(i)]
    if len(ms) < 2: raise ValueError("need at least 2 known movies")
    ms = ms[:3]; states = states or {}; prefs = prefs or {}
    def unk(v): return "unknown" if v in (None, [], "") else v
    rows = [dict(field="Year", values=[m.year for m in ms]),
            dict(field="Genres", values=[", ".join(m.genres) for m in ms]),
            dict(field="Runtime (min, unverified estimate)", values=[unk(m.runtime_min) for m in ms]),
            dict(field="Language", values=[unk(m.language) for m in ms]),
            dict(field="Cast", values=[", ".join(m.cast) for m in ms]),
            dict(field="Mood (editorial)", values=[", ".join(m.mood) for m in ms]),
            dict(field="Themes", values=[", ".join(m.tags) for m in ms]),
            dict(field="Intensity (editorial 1-5)", values=[unk(m.intensity) for m in ms]),
            dict(field="Rating (original notebook, approximate)", values=[unk(m.rating) for m in ms])]
    sims = []
    for i in range(len(ms)):
        for j in range(i + 1, len(ms)):
            a, b = vs.vector_of(ms[i].id), vs.vector_of(ms[j].id)
            sims.append(dict(a=ms[i].title, b=ms[j].title, cosine=round(float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))), 3)))
    shared_g = set.intersection(*[set(m.genres) for m in ms]); shared_m = set.intersection(*[set(m.mood) for m in ms]); shared_t = set.intersection(*[set(m.tags) for m in ms])
    notes = []
    if shared_g: notes.append("Shared genres: " + ", ".join(sorted(shared_g)))
    if shared_m: notes.append("Shared moods: " + ", ".join(sorted(shared_m)))
    if shared_t: notes.append("Shared themes: " + ", ".join(sorted(shared_t)))
    if not (shared_g or shared_m or shared_t): notes.append("No genre, mood or theme is shared by all of them.")
    rts = [(m.runtime_min, m.title) for m in ms if m.runtime_min]
    if len(rts) >= 2: notes.append(f"Shortest (unverified estimate): {min(rts)[1]} ({min(rts)[0]} min); longest: {max(rts)[1]} ({max(rts)[0]} min)")
    for m in ms:
        notes.append(f"{m.title}: {', '.join(m.genres)} from {m.year}; mood {', '.join(m.mood[:3]) or 'unknown'}; intensity {unk(m.intensity)}/5.")
    fit = []
    for m in ms:
        pts, st = [], states.get(m.id, {})
        if personalization:
            pg = [g for g in prefs.get("preferred_genres", []) if g in m.genres]; ex = [g for g in prefs.get("excluded_genres", []) if g in m.genres]
            if pg: pts.append("matches preferred genre " + ", ".join(pg))
            if ex: pts.append("contains excluded genre " + ", ".join(ex))
            if prefs.get("runtime_max") and m.runtime_min: pts.append(("within" if m.runtime_min <= prefs["runtime_max"] else "over") + f" your {prefs['runtime_max']} min runtime preference")
            for s_, t_ in (("liked", "you liked it"), ("disliked", "you disliked it"), ("watched", "already watched"), ("watchlist", "on your watchlist")):
                if st.get(s_): pts.append(t_)
        fit.append(dict(movie_id=m.id, title=m.title, points=pts or (["no taste-profile signals for this film"] if personalization else ["personalization is off"])))
    return dict(movies=[m.model_dump() for m in ms], rows=rows, similarity=sims, notes=notes, fit=fit,
                disclaimer="Comparison uses the knowledge-base metadata only. Unknown values are shown as 'unknown'; runtimes, moods and intensity are editorial estimates.")
