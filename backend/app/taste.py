"""Taste profile + Emotional Aftertaste Engine helpers.

Three clearly separated sources are NEVER blended silently:
  * editorial estimate  - what the dataset's mood tags / DNA suggest the film feels like (expected_aftertaste)
  * your feedback       - the categories YOU ticked in the journal after watching
  * interpretation      - a rule-based comparison of the two (labelled with the app's mode; no LLM is claimed unless one ran)
"""
from __future__ import annotations
from collections import Counter, defaultdict
from .dna import compute_dna, DIMS

AFTERTASTE = ["comforted", "hopeful", "thoughtful", "devastated", "energized", "inspired", "unsettled", "nostalgic", "amazed", "relaxed"]
AFTERTASTE_LABELS = {"comforted": "Warm / comforted", "hopeful": "Hopeful", "thoughtful": "Thoughtful", "devastated": "Devastated", "energized": "Energized",
                     "inspired": "Inspired", "unsettled": "Unsettled", "nostalgic": "Nostalgic", "amazed": "Amazed", "relaxed": "Relaxed"}
# which DESIRED aftertaste (onboarding Q2) each feedback category counts as evidence for
CATEGORY_TO_FEELING = {"comforted": "comforted", "hopeful": "hopeful", "thoughtful": "thoughtful", "devastated": "moved", "energized": "energized",
                       "inspired": "inspired", "unsettled": "terrified", "nostalgic": "comforted", "amazed": "mind-blown", "relaxed": "peaceful"}
# editorial mood tags -> expected aftertaste categories (the 'editorial estimate')
MOOD_TO_AFTERTASTE = {"comforting": "comforted", "heartwarming": "comforted", "feel-good": "comforted", "hopeful": "hopeful", "uplifting": "hopeful", "inspiring": "inspired",
                      "epic": "amazed", "awe": "amazed", "mind-bending": "amazed", "cerebral": "thoughtful", "thoughtful": "thoughtful", "tearjerker": "devastated",
                      "emotional": "devastated", "bittersweet": "devastated", "somber": "devastated", "scary": "unsettled", "dark": "unsettled", "tense": "unsettled",
                      "nostalgic": "nostalgic", "adrenaline": "energized", "thrilling": "energized", "adventurous": "energized", "playful": "relaxed", "whimsical": "relaxed",
                      "funny": "relaxed", "melancholic": "thoughtful"}

def expected_aftertaste(m) -> list[str]:
    c = Counter(MOOD_TO_AFTERTASTE[t] for t in m.mood if t in MOOD_TO_AFTERTASTE)
    return [k for k, _ in c.most_common(3)]

def interpret(m, feelings: list[str], mode_label: str) -> dict:
    exp = expected_aftertaste(m); got = set(feelings)
    hit = [f for f in exp if f in got]; surprise = [f for f in feelings if f not in exp]; missed = [f for f in exp if f not in got]
    if not feelings: txt = "No feeling selected yet."
    elif hit and not surprise: txt = f"Your reaction matches what the editorial tags suggested ({', '.join(hit)})."
    elif hit: txt = f"Partly as expected ({', '.join(hit)}), but you also felt {', '.join(surprise)} which the editorial tags did not predict."
    else: txt = f"Different from the editorial estimate ({', '.join(exp) or 'none'}): you felt {', '.join(feelings)}. Future picks will weigh your feedback over the tags."
    return dict(editorial_estimate=exp, your_feedback=list(feelings), interpretation=txt, interpretation_source=f"rule-based comparison ({mode_label})", missed=missed)

def build_taste(store, db, pid: str, personalization: bool = True) -> dict:
    """Aggregate explicit states + journal into a taste snapshot used by the curator and the discovery features."""
    if not personalization:
        return dict(liked=[], disliked=[], watched=[], delivered={}, penalised={}, genre_affinity={}, centroid=None, journal_entries=0, personalization=False)
    states = store.states(pid); j = store.journal_list(pid)
    liked = {i for i, s in states.items() if s["liked"]}; disliked = {i for i, s in states.items() if s["disliked"]}
    watched = {i for i, s in states.items() if s["watched"]}
    for e in j:
        if e["rating"] and e["rating"] >= 4: liked.add(e["movie_id"])
        if e["rating"] and e["rating"] <= 2: disliked.add(e["movie_id"])
    delivered: dict[str, list[str]] = defaultdict(list)     # feeling -> film ids that delivered it (user feedback)
    penal: dict[str, list[str]] = defaultdict(list)         # feeling -> film ids whose feedback was unsettled/devastated (negative surprise)
    for e in j:
        for c in e["feelings"]:
            f = CATEGORY_TO_FEELING.get(c)
            if f and e["movie_id"] in db.by_id: delivered[f].append(e["movie_id"])
    ga: Counter = Counter()
    for i in liked:
        m = db.get(i)
        if m: ga.update(m.genres)
    for i in disliked:
        m = db.get(i)
        if m: ga.subtract(m.genres)
    pos = [compute_dna(db.get(i)) for i in liked if db.get(i)]
    centroid = {d: sum(x[d] for x in pos) / len(pos) for d in DIMS} if pos else None
    return dict(liked=sorted(liked), disliked=sorted(disliked), watched=sorted(watched), delivered=dict(delivered), genre_affinity=dict(ga),
                centroid=centroid, journal_entries=len(j), personalization=True)
