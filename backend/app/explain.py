"""Per-movie explanation builder (deterministic, derived from real score components and metadata)."""
from __future__ import annotations
from .ranking import COMPONENT_LABELS

def build_card(m, item, cand, intent, prefs, states, personalization, db, checks):
    comp = item["components"]; why = []; matched = []; mism = []; ev = []
    c = intent.constraints
    if intent.anchors:
        names = ", ".join(db.get(a).title for a in intent.anchors if db.get(a))
        shared = set().union(*[set(db.get(a).genres) for a in intent.anchors if db.get(a)]) & set(m.genres)
        why.append(f"Close in plot and feel to {names} (embedding cosine {item['cos_anchor']:.2f})" + (f"; shares genre {', '.join(sorted(shared))}" if shared else ""))
    why.append(f"Semantic match to your request text (cosine {item['cos_query']:.2f})")
    got = [x for x in intent.soft_moods if x in m.mood]
    if got: why.append("Editorial mood tags match: " + ", ".join(got)); matched.append("mood: " + ", ".join(got))
    if comp["actor"]["value"]: why.append("Features " + ", ".join(a for a in intent.actors if any(a.lower() in x.lower() for x in m.cast))); matched.append("actor: " + ", ".join(intent.actors))
    if c.runtime_max is not None and m.runtime_min: matched.append(f"runtime {m.runtime_min} min (limit {c.runtime_max}; unverified estimate)")
    if c.languages: matched.append(f"language {m.language}")
    if c.include_genres: matched.append("genre: " + ", ".join(sorted(set(c.include_genres) & set(m.genres))))
    if c.family_friendly: matched.append("family-friendly per editorial descriptors")
    if c.intensity_max: matched.append(f"intensity {m.intensity}/5 (limit {c.intensity_max})")
    if personalization:
        pg = [g for g in prefs.get("preferred_genres", []) if g in m.genres]
        if pg: why.append("Matches your preferred genres: " + ", ".join(pg)); matched.append("preferred genre: " + ", ".join(pg))
        if comp["like_affinity"]["value"] > 0.35: why.append("Similar in feel to films you liked"); matched.append("similar to liked films")
        if comp["dislike_penalty"]["value"] > 0.5: mism.append("Resembles a film you disliked (score reduced)")
    missing = [x for x in intent.soft_moods if x not in m.mood]
    if missing: mism.append("Not tagged with requested mood: " + ", ".join(missing) + " (editorial tags)")
    av = [x for x in intent.avoid_moods if x in m.mood]
    if av: mism.append("Carries a mood you wanted to avoid: " + ", ".join(av))
    lv = m.descriptor_levels()
    strong = [k for k, v in lv.items() if v in ("strong",) and k != "themes"]
    if strong: mism.append("Strong content (editorial, unverified): " + ", ".join(strong))
    if m.runtime_min and not m.runtime_verified: mism.append("Runtime is an unverified editorial estimate")
    if personalization and prefs.get("preferred_genres") and not any(g in m.genres for g in prefs["preferred_genres"]): mism.append("Outside your preferred genres")
    if m.rating is None: mism.append("No rating available in the knowledge base")
    ev.append(dict(type="synopsis", text=m.synopsis))
    if m.mood: ev.append(dict(type="mood_tags (editorial)", text=", ".join(m.mood)))
    if m.tags: ev.append(dict(type="themes", text=", ".join(m.tags)))
    if m.review_demo: ev.append(dict(type="demo_review (written for the original notebook, not a real quote)", text=m.review_demo))
    if cand:
        ev.append(dict(type="retrieval", text="; ".join(f"{h['tool']}" + (f" cosine {h['cosine']:.3f} / distance {h['distance']:.3f}" if h.get("cosine") is not None and h.get("distance") is not None else "") for h in cand[:4])))
    breakdown = [dict(key=k, label=COMPONENT_LABELS[k], **v) for k, v in comp.items() if v["value"] or k in ("semantic",)]
    d = m.model_dump(); st = states.get(m.id, {})
    return dict(movie=d, family_friendly=m.family_friendly, state=st, rank=item.get("mmr", {}).get("position"), score=item["score"],
                why=why, matched_preferences=matched, potential_mismatches=mism, evidence=ev, score_breakdown=breakdown,
                mmr=item.get("mmr"), verification=checks)
