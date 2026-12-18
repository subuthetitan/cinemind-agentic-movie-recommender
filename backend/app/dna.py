"""Cinematic DNA: a 9-dimension profile per film, derived DETERMINISTICALLY from the existing editorial fields
(mood tags, genres, themes/tags, 1-5 intensity). It is an *editorial estimate*, not an objective measurement.

value[d] = clip(BASE[d] + sum(mood contributions) + sum(genre contributions) + sum(theme contributions) + intensity term, 0, 1)
The full mapping tables below are the documentation (see docs/CINEMATIC_DNA.md).
"""
from __future__ import annotations
import colorsys
import math
from typing import Iterable

DIMS = ["emotional_intensity", "humour", "intellectual_complexity", "visual_atmosphere", "pacing",
        "romance", "suspense", "comfort", "narrative_experimentation"]
DIM_LABELS = {"emotional_intensity": "Emotional intensity", "humour": "Humour", "intellectual_complexity": "Intellectual complexity",
              "visual_atmosphere": "Visual atmosphere", "pacing": "Pacing", "romance": "Romance", "suspense": "Suspense",
              "comfort": "Comfort", "narrative_experimentation": "Narrative experimentation"}
DNA_LABEL = "Editorial estimate (derived from editorial mood tags, genres, themes and intensity) - not an objective measurement"

BASE = {d: 0.15 for d in DIMS}
BASE["pacing"] = 0.5   # neutral pace unless evidence moves it

E, H, I, V, P, R, S, C, N = DIMS
MOOD = {
    "funny": {H: .6}, "playful": {H: .35, C: .1}, "quirky": {H: .25, N: .2}, "absurd": {H: .35, N: .3}, "whimsical": {H: .15, V: .25, C: .2},
    "heartwarming": {C: .5, E: .15}, "comforting": {C: .6}, "feel-good": {C: .45, H: .2}, "uplifting": {C: .3, E: .1}, "hopeful": {C: .25},
    "nostalgic": {C: .2, E: .1}, "romantic": {R: .5, E: .1}, "tearjerker": {E: .5, R: .1}, "emotional": {E: .4}, "bittersweet": {E: .3, R: .1},
    "melancholic": {E: .25, V: .1}, "somber": {E: .3, P: -.2}, "intense": {E: .35, S: .15, P: .1}, "gritty": {E: .2, S: .1},
    "dark": {E: .2, S: .2, C: -.2}, "tense": {S: .4, P: .1}, "suspenseful": {S: .5}, "thrilling": {S: .3, P: .3}, "adrenaline": {P: .45, S: .1},
    "scary": {S: .3, E: .2, C: -.3}, "mind-bending": {I: .5, N: .45}, "cerebral": {I: .55}, "thoughtful": {I: .3, P: -.15},
    "stylish": {V: .45}, "awe": {V: .4, E: .1}, "epic": {V: .3, P: .05, E: .15}, "adventurous": {P: .2}, "inspiring": {C: .15, E: .2},
}
GENRE = {
    "Comedy": {H: .4}, "Animation": {H: .1, C: .15, V: .15}, "Romance": {R: .55}, "Thriller": {S: .45, P: .15}, "Horror": {S: .35, E: .2, C: -.25},
    "Mystery": {S: .3, I: .2}, "Sci-Fi": {I: .15, N: .1, V: .15}, "Fantasy": {V: .2}, "Family": {C: .3, H: .1}, "Adventure": {P: .2},
    "Action": {P: .3}, "Crime": {S: .15}, "War": {E: .25}, "Drama": {E: .15}, "Musical": {C: .1, V: .1}, "Music": {V: .05},
    "Biography": {I: .1}, "History": {I: .1}, "Sport": {P: .1, C: .05},
}
THEME = {
    "nonlinear": {N: .35}, "twist": {N: .15, S: .1}, "dreams": {N: .2, I: .15}, "multiverse": {N: .2, I: .15}, "time": {N: .2, I: .15},
    "memory loss": {N: .25, I: .15}, "identity": {I: .15, N: .1}, "black and white": {V: .25}, "noir": {V: .2, S: .1}, "psychological": {S: .2, I: .2},
    "romance": {R: .2}, "love": {R: .2}, "love story": {R: .2}, "heist": {P: .1}, "absurd": {N: .2, H: .2}, "survival": {S: .15, E: .1},
    "kindness": {C: .1}, "friendship": {C: .1}, "family": {C: .1}, "artificial intelligence": {I: .1}, "dystopia": {I: .1},
}

def _clip(x: float) -> float: return max(0.0, min(1.0, x))

def compute_dna(m) -> dict[str, float]:
    """Deterministic 9-dim DNA for a Movie (see module docstring)."""
    v = dict(BASE)
    for t in m.mood:
        for d, w in MOOD.get(t, {}).items(): v[d] += w
    for g in m.genres:
        for d, w in GENRE.get(g, {}).items(): v[d] += w
    for t in m.tags:
        for d, w in THEME.get(t, {}).items(): v[d] += w
    if m.intensity: v[E] += (m.intensity - 1) * 0.1
    return {d: round(_clip(x), 3) for d, x in v.items()}

def color_signature(dna: dict[str, float]) -> str:
    """A hue derived from the DNA (warm = comfort/humour, rose = romance, cool = suspense/complexity); purely a visual encoding."""
    warm = dna[C] + dna[H]; cool = dna[S] + dna[I]; rose = dna[R]
    tot = warm + cool + rose + 1e-9
    hue = (warm * 32 + cool * 215 + rose * 345) / tot
    sat = 0.35 + 0.35 * dna[E]; light = 0.62 - 0.18 * dna[S] + 0.06 * dna[C]
    r, g, b = colorsys.hls_to_rgb(hue / 360.0, _clip(light), _clip(sat))
    return "#%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255))

# ---------------------------------------------------------------- target vectors (dim -> (value, weight))
Target = dict[str, tuple[float, float]]
FEELING_TARGET: dict[str, Target] = {
    "comforted": {C: (.9, 1.0), E: (.3, .5), S: (.1, .6), H: (.4, .3), P: (.4, .3)},
    "inspired": {E: (.6, .7), C: (.5, .5), V: (.6, .4), S: (.2, .2), R: (.2, .1)},
    "moved": {E: (.9, 1.0), R: (.4, .3), C: (.4, .3), H: (.2, .2)},
    "laughing": {H: (.9, 1.0), C: (.6, .4), S: (.1, .4), E: (.3, .3), P: (.6, .2)},
    "mind-blown": {N: (.9, 1.0), I: (.9, .9), S: (.5, .3)},
    "hopeful": {C: (.7, .8), E: (.5, .6), S: (.15, .4)},
    "thoughtful": {I: (.8, .9), P: (.3, .5), E: (.5, .4)},
    "terrified": {S: (.9, 1.0), E: (.7, .6), C: (.05, .6)},
    "energized": {P: (.9, 1.0), S: (.5, .4), C: (.5, .2), H: (.4, .2)},
    "peaceful": {P: (.2, .8), S: (.05, .8), C: (.8, .8), V: (.6, .3), E: (.3, .3)},
}
# what fits the viewer's CURRENT state ("meet me where I am") - a separate variable from the desired feeling
MOOD_TARGET: dict[str, Target] = {
    "happy": {H: (.6, .6), C: (.6, .4), S: (.15, .3)},
    "exhausted": {I: (.15, 1.0), P: (.35, .5), E: (.3, .4), S: (.15, .4)},
    "nostalgic": {C: (.7, .5), E: (.5, .4)},
    "lonely": {C: (.8, .8), R: (.4, .3), E: (.5, .3)},
    "adventurous": {P: (.8, .8), V: (.6, .4)},
    "romantic": {R: (.9, 1.0), C: (.5, .3)},
    "curious": {I: (.8, .7), N: (.6, .5)},
    "stressed": {C: (.9, 1.0), S: (.05, .9), P: (.3, .3)},
    "need comfort": {C: (1.0, 1.0), S: (.05, .5)},
    "ready to be emotionally destroyed": {E: (1.0, 1.0), R: (.4, .2)},
    "something weird": {N: (.9, 1.0), H: (.4, .3), V: (.6, .3)},
}
# editorial mood tags that each choice points to (used as a transparent tag-overlap component)
FEELING_TAGS = {
    "comforted": ["comforting", "heartwarming", "feel-good"], "inspired": ["inspiring", "uplifting", "epic"], "moved": ["emotional", "tearjerker", "bittersweet"],
    "laughing": ["funny", "playful", "absurd", "quirky"], "mind-blown": ["mind-bending", "cerebral", "stylish"], "hopeful": ["hopeful", "uplifting", "inspiring"],
    "thoughtful": ["thoughtful", "cerebral", "melancholic"], "terrified": ["scary", "tense", "suspenseful", "dark"], "energized": ["adrenaline", "thrilling", "adventurous"],
    "peaceful": ["comforting", "whimsical", "awe", "nostalgic"],
}
MOOD_TAGS = {
    "happy": ["feel-good", "funny", "uplifting"], "exhausted": ["comforting", "feel-good", "playful"], "nostalgic": ["nostalgic", "heartwarming"],
    "lonely": ["heartwarming", "comforting", "hopeful"], "adventurous": ["adventurous", "epic", "thrilling"], "romantic": ["romantic", "heartwarming"],
    "curious": ["cerebral", "thoughtful", "mind-bending"], "stressed": ["comforting", "whimsical", "feel-good"], "need comfort": ["comforting", "heartwarming"],
    "ready to be emotionally destroyed": ["tearjerker", "emotional", "bittersweet", "melancholic"], "something weird": ["quirky", "absurd", "mind-bending", "whimsical"],
}
FEELINGS = list(FEELING_TARGET)
MOODS = list(MOOD_TARGET)

def merge_targets(parts: Iterable[Target]) -> Target:
    """Weighted merge of several targets: per dim, weight-averaged value, summed weight."""
    acc: dict[str, list[float]] = {}
    for t in parts:
        for d, (val, w) in t.items():
            a = acc.setdefault(d, [0.0, 0.0]); a[0] += val * w; a[1] += w
    return {d: (a[0] / a[1], a[1]) for d, a in acc.items() if a[1] > 0}

def weighted_match(target: Target, dna: dict[str, float]) -> float:
    """1 - weighted mean absolute difference over the dims the target cares about (1.0 = perfect, 0 = opposite)."""
    if not target: return 0.5
    num = sum(w * abs(val - dna[d]) for d, (val, w) in target.items()); den = sum(w for _, w in target.values())
    return round(1.0 - num / den, 4)

def cosine(a: dict[str, float], b: dict[str, float]) -> float:
    na = math.sqrt(sum(a[d] ** 2 for d in DIMS)); nb = math.sqrt(sum(b[d] ** 2 for d in DIMS))
    return sum(a[d] * b[d] for d in DIMS) / (na * nb) if na and nb else 0.0

def dna_distance(a: dict[str, float], b: dict[str, float]) -> float:
    return sum(abs(a[d] - b[d]) for d in DIMS) / len(DIMS)

def top_dims(dna: dict[str, float], n=3) -> list[str]:
    return [d for d, _ in sorted(dna.items(), key=lambda kv: -kv[1])[:n]]

def dna_payload(m) -> dict:
    dna = compute_dna(m)
    return dict(dims=dna, labels=DIM_LABELS, color=color_signature(dna), label=DNA_LABEL, order=DIMS)
