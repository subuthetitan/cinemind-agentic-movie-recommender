"""Discovery features built on the same dataset/DNA/embeddings: content limits, novelty (Anti-Algorithm), Double Feature Curator,
Mystery Movie clues and an 'obscurity' proxy. Everything is derived from dataset fields; nothing is looked up or invented."""
from __future__ import annotations
import itertools, re
import numpy as np
from .dna import compute_dna, DIM_LABELS, DIMS, dna_distance, top_dims, color_signature, cosine as dna_cos

CONTENT_LIMITS = {
    "family_friendly": "Family-friendly only",
    "no_graphic_violence": "No graphic violence",
    "no_horror_scares": "No horror / scares",
    "no_strong_language": "No strong language",
    "no_sexual_content": "No sexual content",
    "no_heavy_themes": "No heavy themes (grief, death, abuse...)",
}

def content_violations(m, limits: list[str]) -> list[str]:
    lv = m.descriptor_levels(); out = []
    for l in limits:
        if l == "family_friendly" and not m.family_friendly: out.append("not family-friendly per editorial descriptors")
        elif l == "no_graphic_violence" and lv.get("violence") == "strong": out.append("strong violence")
        elif l == "no_horror_scares" and (lv.get("scary") in ("moderate", "strong") or "Horror" in m.genres): out.append("scary / horror content")
        elif l == "no_strong_language" and lv.get("language") == "strong": out.append("strong language")
        elif l == "no_sexual_content" and lv.get("sexual") in ("mild", "moderate", "strong"): out.append("sexual content")
        elif l == "no_heavy_themes" and "themes" in lv: out.append(f"heavy theme: {lv['themes']}")
    return out

# ---------------------------------------------------------------- centrality / obscurity
def centrality(vs) -> dict[str, float]:
    V = np.asarray(vs.vectors, dtype=float); V = V / (np.linalg.norm(V, axis=1, keepdims=True) + 1e-9)
    S = V @ V.T; n = len(V)
    mean = (S.sum(1) - 1.0) / (n - 1)
    return {m.id: float(mean[i]) for i, m in enumerate(vs.db.movies)}

def obscurity(vs) -> dict[str, float]:
    """PROXY ONLY: 1 - percentile rank of mean embedding similarity to the rest of the library. There is no popularity data in the dataset."""
    c = centrality(vs); order = sorted(c, key=c.get); n = len(order)
    return {mid: 1.0 - (i / (n - 1)) for i, mid in enumerate(order)}   # least central -> highest obscurity? order ascending => i=0 least central
# NOTE: least central film has i=0 -> obscurity 1.0 (most 'unusual' in embedding space).

# ---------------------------------------------------------------- novelty / anti-algorithm
NOVELTY_W = dict(decade=0.30, genre=0.30, international=0.20, off_centre=0.20)
def novelty(m, taste_movies: list, db, obs: dict[str, float]) -> dict:
    """novelty = 0.30*decade_distance + 0.30*genre_unfamiliarity + 0.20*non-English + 0.20*obscurity-proxy  (each in [0,1]).
    decade_distance = min(|decade - d_t|)/60 over the viewer's liked/watched films (0.5 when no history); genre_unfamiliarity = share of the film's genres never seen."""
    if taste_movies:
        dd = min(abs(m.year - t.year) for t in taste_movies); decade = min(1.0, dd / 60.0)
        seen = {g for t in taste_movies for g in t.genres}; genre = len([g for g in m.genres if g not in seen]) / max(1, len(m.genres))
    else:
        decade, genre = 0.5, 0.5
    intl = 0.0 if (m.language or "English") == "English" else 1.0
    comp = dict(decade=round(decade, 3), genre=round(genre, 3), international=intl, off_centre=round(obs.get(m.id, 0.5), 3))
    return dict(score=round(sum(NOVELTY_W[k] * comp[k] for k in comp), 4), components=comp)

def anti_algorithm(db, vs, taste: dict, pool: list[str], base_fit: dict[str, float], k=5, min_fit_pct=0.35) -> list[dict]:
    """Rank the pool (already filtered by the viewer's hard constraints) by novelty, requiring base fit above the `min_fit_pct` quantile.
    final = 0.65*novelty + 0.35*base_fit."""
    obs = obscurity(vs); tm = [db.get(i) for i in (taste.get("liked", []) + taste.get("watched", [])) if db.get(i)]
    fits = sorted(base_fit.get(i, 0) for i in pool); thr = fits[int(len(fits) * min_fit_pct)] if fits else 0
    out = []
    for i in pool:
        m = db.get(i)
        if not m or base_fit.get(i, 0) < thr or i in taste.get("watched", []) or i in taste.get("disliked", []): continue
        n = novelty(m, tm, db, obs); final = 0.65 * n["score"] + 0.35 * base_fit.get(i, 0)
        out.append(dict(id=i, novelty=n, base_fit=round(base_fit.get(i, 0), 3), score=round(final, 4), departure=_departure(m, n, tm)))
    out.sort(key=lambda x: -x["score"]); return out[:k]

def _departure(m, n, tm) -> str:
    c = n["components"]; bits = []
    if c["international"]: bits.append(f"it is in {m.language}, not English")
    if c["decade"] >= 0.3 and tm: bits.append(f"it is from {m.year}, far from the decades of films you usually pick")
    if c["genre"] >= 0.5 and tm: bits.append("it leans on genres you rarely pick: " + ", ".join(g for g in m.genres if g not in {x for t in tm for x in t.genres}))
    if c["off_centre"] >= 0.7: bits.append("it sits away from the centre of the library in embedding space (a proxy for 'less mainstream'; there is no popularity data)")
    if not tm: bits.append("you have no history yet, so novelty is measured against the whole library")
    return "A deliberate departure: " + "; ".join(bits) + "." if bits else "A mild departure from your usual choices."

# ---------------------------------------------------------------- double feature
PRESETS = {
    "comfort": dict(label="Comfort double", fit=lambda d, m: 0.6 * d["comfort"] + 0.2 * (1 - d["suspense"]) + 0.2 * (1 - d["intellectual_complexity"]), max_int=3),
    "psychological": dict(label="Psychological thriller night", fit=lambda d, m: 0.5 * d["suspense"] + 0.3 * d["intellectual_complexity"] + 0.2 * d["narrative_experimentation"], max_int=5),
    "nostalgic": dict(label="Nostalgia night", fit=lambda d, m: (0.6 if "nostalgic" in m.mood else 0.0) + (0.25 if m.year < 2005 else 0.0) + 0.15 * d["comfort"], max_int=4),
    "scifi": dict(label="Sci-fi night", fit=lambda d, m: (0.5 if "Sci-Fi" in m.genres else 0.0) + 0.25 * d["intellectual_complexity"] + 0.25 * d["visual_atmosphere"], max_int=5),
    "date": dict(label="Date night", fit=lambda d, m: 0.45 * d["romance"] + 0.25 * d["humour"] + 0.2 * d["comfort"] + 0.1 * (1 - d["suspense"]), max_int=3),
    "international": dict(label="Around the world", fit=lambda d, m: (0.7 if (m.language or "English") != "English" else 0.0) + 0.3 * d["visual_atmosphere"], max_int=5),
}

def double_features(db, preset: str, budget_min: int, exclude: list[str] | None = None, limits: list[str] | None = None, k=3) -> dict:
    if preset not in PRESETS: raise ValueError("unknown preset")
    P = PRESETS[preset]; exclude = set(exclude or []); limits = limits or []
    cands = []
    for m in db.movies:
        if m.id in exclude or not m.runtime_min or content_violations(m, limits) or (m.intensity or 3) > P["max_int"] + 1: continue
        d = compute_dna(m); cands.append((m, d, max(0.0, P["fit"](d, m))))
    cands.sort(key=lambda x: -x[2]); pool = cands[:30]
    pairs = []
    for (a, da, fa), (b, db_, fb) in itertools.combinations(pool, 2):
        total = a.runtime_min + b.runtime_min
        if total > budget_min: continue
        contrast = dna_distance(da, db_); shared = set(a.tags) & set(b.tags) | (set(a.mood) & set(b.mood))
        first, second = (a, b) if (da["pacing"] <= db_["pacing"]) else (b, a)    # gentler pace first
        # pair score: preset fit (0.6), some contrast so it is not the same film twice (0.15), shared threads (0.15), runtime-budget use (0.1)
        s = 0.6 * (fa + fb) / 2 + 0.15 * min(1.0, contrast * 3) + 0.15 * min(1.0, len(shared) / 3) + 0.1 * (total / budget_min)
        why = [f"Both fit '{P['label']}' (editorial DNA)", f"Total runtime {total} min within your {budget_min} min budget (runtimes are editorial estimates)"]
        if shared: why.append("Shared threads: " + ", ".join(sorted(shared)[:4]))
        why.append(f"Order: {first.title} first (gentler pacing), then {second.title}")
        pairs.append(dict(first=first.id, second=second.id, total_runtime=total, score=round(s, 4), why=why, shared=sorted(shared)))
    pairs.sort(key=lambda p: -p["score"])
    seen, out = set(), []
    for p in pairs:                       # keep pairs diverse: no film appears in more than one suggestion
        if p["first"] in seen or p["second"] in seen: continue
        seen |= {p["first"], p["second"]}; out.append(p)
        if len(out) >= k: break
    return dict(preset=preset, label=P["label"], budget_min=budget_min, pairs=out,
                note=None if out else "No pair of films fits that runtime budget and content limits. Try a longer budget.")

# ---------------------------------------------------------------- mystery movie
def _decade(y): return f"{y // 10 * 10}s"
def mystery_clues(m, has_real_poster: bool) -> list[dict]:
    """Progressive, non-spoiler clues. Title words and cast names are scrubbed; only broad dataset facts are used."""
    dna = compute_dna(m); words = {w for w in re.findall(r"[a-z0-9']+", m.title.lower()) if len(w) > 2}
    def safe(t): return not (set(re.findall(r"[a-z0-9']+", t.lower())) & words)
    tags = [t for t in m.tags if safe(t)]
    clues = [
        dict(kind="palette", title="Colour signature", text="The film's editorial colour signature (derived from its Cinematic DNA, not from a poster):", color=color_signature(dna)),
        dict(kind="atmosphere", title="Atmosphere", text="Atmosphere: " + ", ".join(t for t in m.mood[:3] if safe(t)) + f". Strongest DNA traits: {', '.join(DIM_LABELS[d].lower() for d in top_dims(dna, 2))}."),
        dict(kind="genre", title="Genre", text="Genres: " + " / ".join(m.genres)),
        dict(kind="decade", title="Era", text=f"Released in the {_decade(m.year)}. Original language: {m.language or 'unknown'}."),
        dict(kind="theme", title="A thematic hint", text=("One theme running through it: " + tags[0]) if tags else "Its themes are too revealing to hint at without spoilers."),
        dict(kind="runtime", title="Length", text=f"Runtime is roughly {round(m.runtime_min / 15) * 15} minutes (editorial estimate)." if m.runtime_min else "Runtime unknown."),
    ]
    if has_real_poster: clues.append(dict(kind="poster_blur", title="A blurred poster", text="A heavily blurred look at the real poster."))
    return clues
