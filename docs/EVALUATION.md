# Evaluation (actual results)

Script: `.venv\Scripts\python backend\scripts\evaluate.py` (raw output: `docs/eval_results.json`). Offline mode, embedding model all-MiniLM-L6-v2.

**Set:** 35 hand-labelled queries (expected relevant films listed per query in the script), 16 with checkable hard constraints, 6 multi-turn follow-up cases, 15 queries for the exclusion check.
**Baseline:** semantic-only - one Chroma search of the raw query, top-5, no filters, no profile.
**Enhanced:** the full agent pipeline (top-5 shown).

| Metric (35 queries) | Baseline | Enhanced |
|---|---|---|
| hit@5 (any relevant film in top 5) | 0.914 | 0.971 |
| precision@5 (over returned items) | 0.429 | 0.684 |
| recall@5 (vs min(5, #relevant)) | 0.545 | 0.746 |
| MRR | 0.694 | 0.895 |
| constraint compliance (16 constrained queries) | 0.500 | 1.000 |
| grounding (all ids exist in KB) | 1.000 | 1.000 |
| empty results | 0 | 0 |

Follow-up consistency: **6/6** cases passed ("shorter" keeps anchor + enforces runtime; "what about animated"; "less intense"; "remove watched"; "something else" avoids repeats; adding a runtime keeps the earlier mood).
Watched/watchlist/disliked exclusion: 45 marked films over 15 queries -> **0** violations by the agent, 45 by the baseline (the baseline has no profile, so this comparison is trivially expected).
The only enhanced miss on hit@5: "psychological drama about obsession".

## Caveats (important)
- Small, hand-labelled set by the project author; labels are subjective; numbers are indicative, not a benchmark.
- **Not a held-out test:** the first evaluation run gave enhanced constraint compliance 0.963 (one query, "funny animated ... whole family", mis-parsed "family" as a genre). I then fixed the NLU regex and re-ran; the table above is the re-run. Other figures moved slightly (precision 0.690 -> 0.684, MRR 0.881 -> 0.895).
- Constraint compliance is measured with the same editorial metadata the filters use, so it shows the filters are applied correctly, not that the metadata is true.
- Grounding is 1.0 for the baseline too, because Chroma only contains KB films.
- Evaluates offline mode only; live-mode quality was not measured (no API key).
