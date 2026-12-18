# In-person demo script (about 8 minutes)

**Before:** double-click `RUN.bat` (or `RUN.bat nobrowser` and open http://localhost:3103). Wait for "Both services are healthy". Settings -> "Reset demo data" for a clean start (profile "Demo viewer (synthetic)").

1. **Open Discover.** Point at the amber pill: *Offline demo mode (simulated, rule-based)*. Say: "No API key is configured, so language understanding is rule-based and labelled; retrieval, ranking and verification are real."
2. **Ask:** type `Something like Interstellar, but more hopeful` in the hero box. Expect Studio with The Martian, Star Wars: A New Hope, Contact, WALL-E, Arrival, Gravity.
3. **Reasons:** open "Why this film" on The Martian: closeness to Interstellar (cosine), mood match "hopeful", score bars (+0.500 semantic, +0.180 mood...), mismatches ("runtime is an unverified editorial estimate"), evidence, verification checks. Mention "ranking score, not a probability".
4. **Inspect the agent:** click "Inspect this run". Show pipeline strip (query -> embedding -> vector search -> retrieved -> filtering -> reranking -> response), the highlighted graph, the activity table (find_similar_movies, search_by_mood... with cosine/distance), and the "What makes this different from ordinary RAG?" panel.
5. **Back to Studio**, press the bookmark on the first card (watchlist) and the thumbs-down on the second (dislike). Go to Taste, select preferred genre *Drama*.
6. **Follow-up:** type or click `something shorter`. Point at the note: "'shorter' interpreted as at most N min", the Interstellar anchor is kept, watchlisted and disliked films are gone, the preferred-genre bar appears in the breakdown.
7. **Honest limits:** ask `Hindi movie under 100 minutes` -> two rewrite loops in the Inspector, then "No film ... satisfies all hard constraints" and which constraint would help.
8. **Compare:** tick the compare button on two cards -> Compare page (metadata table, unknown values shown as "unknown", embedding similarity, fit with your profile). Optional: ask `compare Inception and Interstellar` in the Studio.
9. **Universe:** show the t-SNE map, select a film; read the "approximate projection" disclaimer.
10. **Settings:** show embedding model, Chroma count, mode explanation, About.

**Concepts demonstrated:** tool use, planning, conditional edges and bounded loops, state/memory across turns, hard vs soft constraints, hybrid reranking + MMR, verification/grounding, explainability, personalization with user control, offline vs live honesty.
**Expected pitfalls to mention proactively:** live mode not tested against a real API; editorial metadata; small KB.
**Stop:** `STOP.bat`.
