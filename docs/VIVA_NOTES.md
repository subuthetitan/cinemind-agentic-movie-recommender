# Viva notes (specific to this implementation)

**Q: What is agentic about this versus RAG?** The control flow reacts to intermediate results: if fewer than 3 films survive the hard filters it rewrites and re-searches (max 2 loops), else it states a limitation; a verifier node can reject picks; tool calls are planned per request; conversation state resolves follow-ups. See `agent.py` (11 nodes, conditional edges).

**Q: Is an LLM deciding things without an API key?** No. Offline mode uses regex/vocabulary rules for intent and templates for text, and says "Offline demo mode (simulated)" everywhere. Embeddings, Chroma search, filtering, ranking, MMR and verification are real in both modes.

**Q: What happens with an API key?** Intent extraction, tool selection, query rewriting and the intro text come from the LLM through Pydantic-validated JSON; filtering/ranking/verification remain deterministic. Failures are shown as "degraded" with the reason; text naming a film that was not recommended is discarded. **Limitation: live mode was never run against a real API**; it is tested with a fake provider and a mocked HTTP transport.

**Q: Hard vs soft constraints?** Hard: runtime, language, genres in/out, year, family-friendly, intensity cap, cast, watched/disliked/watchlist exclusions - enforced in `verification.violated` twice (filtering and verification). Soft: moods, genre overlap, taste - only change the score.

**Q: How is the score computed? Is it a probability?** Weighted sum of documented components (`ranking.WEIGHTS`) then MMR (lambda 0.75). Weights are hand-set, not learned. It is not a probability or predicted rating.

**Q: How do you prevent hallucinated movies?** Candidates only come from Chroma/metadata tools over the KB; verifier checks id existence; LLM text is checked for stray titles. Evaluation: grounding 1.0.

**Q: Why is "shorter" ambiguous and how do you handle it?** It is relative. We define it as at most (median runtime of the previous results - 1) (or below the anchor film's runtime) and tell the user the interpretation. Runtimes are unverified estimates, which is also disclosed.

**Q: Where does data come from? Are ratings real?** 32 films and their ratings are from the workshop notebook ("approximate"); 73 films were added with original synopses; no ratings invented (null). Moods/intensity/descriptors are editorial.

**Q: Why ChromaDB persistent / idempotent?** Start-ups `upsert` by id into a collection keyed by dataset fingerprint + embedder, so restarts never duplicate or mix vectors (tested).

**Q: What was fixed from the original notebook?** Global `last_found`, fixed thread id, Colab code, hardcoded API keys (removed, not reused), single tool, no constraints, no verification, no persistence.

**Q: Personalization and privacy?** Per-profile SQLite on the local machine; toggle off to ignore it; reset clears it; the agent only suggests profile changes. Profiles are a selector, not authentication.

**Q: Limitations?** Small KB; rule-based NLU is brittle; editorial metadata; weak extra picks when few films fit; t-SNE map is approximate; live mode untested with a real LLM; offline rewrite loops mostly just widen k.

**Q: Evaluation?** 35 hand-labelled queries: hit@5 0.914 -> 0.971, precision@5 0.43 -> 0.68, MRR 0.69 -> 0.90, constraint compliance 0.50 -> 1.00; small and not held-out (see EVALUATION.md).

## CineMind 2.0 additions

**Q: What is new in the agent?** `curator.py`: onboarding_extraction -> taste_profile_retrieval -> constraint_analysis -> semantic_retrieval -> metadata_enrichment -> hard_constraint_validation -> personalization_ranking -> diversity_optimisation -> verification -> (refine, max 2 loops | limitation_response) -> generate_recs -> update_session. The UI shows events from `graph.stream(stream_mode="updates")` over SSE: no artificial delays.

**Q: Current mood vs desired feeling?** Separate score components (`dna_mood`, `dna_feeling`, plus separate tag components); a test shows changing only the feeling changes the top pick.

**Q: Can the explanation hallucinate?** Explanations are templates over dataset fields; each claim is stored as (field, value) and re-checked in `verification` (mood tag present, runtime/intensity equal, DNA match recomputed, journal entry exists). Counts are shown in the workflow panel.

**Q: How does feedback change recommendations?** Journal feelings map to desired feelings (`CATEGORY_TO_FEELING`); candidates whose DNA is close to a film that delivered the feeling you now want get the `feedback` component; ratings >=4 / <=2 act as like / dislike; watched films are excluded.

**Q: Where do the posters and trailers come from, and why are there no IMDb / Rotten Tomatoes scores?** Posters and trailers come from TMDB. A real TMDB run (105/105 films matched on title and year) was exported to `data/media_snapshot.json`, which the app serves, labelled `Cached (retrieved 2026-12-18) - TMDB`, when no key is configured; a key switches to live data. IMDb and Rotten Tomatoes critics scores need an OMDb key and are shown as "needs OMDB_API_KEY". The live-provider code is otherwise tested with mocked HTTP; unavailable states are explicit. Letterboxd and RT audience scores have no permitted API, so they are links only. TMDB score is never labelled IMDb.

**Q: Fairness in the matchmaker?** Hard exclusions per person first, then 0.5*min + 0.35*mean + 0.15*shared, with a per-film note on who compromises most. Local profiles only.

**Q: Is DNA objective?** No - a deterministic re-expression of editorial tags (`CINEMATIC_DNA.md`), labelled as an estimate.
