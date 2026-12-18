# Cinematic DNA (editorial estimate, not objective)

Nine dimensions in [0,1]: emotional intensity, humour, intellectual complexity, visual atmosphere, pacing, romance, suspense, comfort, narrative experimentation.

`value[d] = clip(base[d] + Σ mood contributions + Σ genre contributions + Σ theme contributions + (intensity-1)*0.1 for emotional intensity, 0, 1)` with base 0.15 (pacing 0.5). The complete tables (e.g. `funny -> humour +0.6`, `mind-bending -> complexity +0.5, experimentation +0.45`, `Horror -> suspense +0.35, comfort -0.25`, `nonlinear -> experimentation +0.35`) are in `backend/app/dna.py` (`MOOD`, `GENRE`, `THEME`). Deterministic and unit-tested; it only re-expresses the existing editorial tags, so it inherits their subjectivity and is labelled so everywhere.

**Ranking use.** Desired aftertaste (Q2) and current mood (Q1) are separate variables: each maps to a target `{dim: (value, weight)}`; match = `1 - Σ w|t-d| / Σ w` (weighted L1; cosine is used for film-to-film comparison). Score = `0.28 dna_feeling + 0.10 dna_mood + 0.12 tag_feeling + 0.05 tag_mood + 0.15 semantic + 0.06 context + 0.10 taste + 0.07 feedback + 0.05 familiarity + 0.05 pacing - 0.15 dislike - 0.10 intensity_over` (not a probability). Colour signature: hue from warm (comfort+humour) vs cool (suspense+complexity) vs rose (romance).

**Other formulas.** Novelty = 0.30 decade distance + 0.30 genre unfamiliarity + 0.20 non-English + 0.20 obscurity proxy (1 − percentile of mean embedding similarity; there is no popularity data). Anti-Algorithm final = 0.65 novelty + 0.35 base fit. Matchmaker group = 0.5 min + 0.35 mean + 0.15 shared interest after per-viewer hard exclusions.
