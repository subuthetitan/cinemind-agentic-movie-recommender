# Technical explanation

All statements below describe the code in `backend/app/`.

## 1. Data flow
1. `dataset.py` loads `data/movies.json` into validated `Movie` records. `Movie.to_text()` builds the searchable string (title, genres, mood, themes, cast, plot, demo review) - the successor of the notebook's `movie_to_text`.
2. `embeddings.py` encodes texts with all-MiniLM-L6-v2 (HF cache in `.cache/hf`). If the model cannot load, a TF-IDF embedder is used and the reason is shown in Settings (`/api/status`).
3. `vectorstore.py` upserts vectors into a persistent ChromaDB collection named `movies_<kind>_<dataset fingerprint>`; `upsert` by movie id makes start-ups idempotent (tested: no duplicates). A changed dataset or embedder gets a new collection, vectors are never mixed.
4. `agent.py` runs the graph per request. State lives in the LangGraph state object and SQLite (`store.py`), never in module globals.
5. `main.py` exposes the API; the React app only renders what the API returns.

## 2. Graph nodes (what each does)
| Node | Deterministic part | LLM part (live only) |
|---|---|---|
| intent_extraction | `nlu.parse_message`: titles ("like X"), cast, runtime ("under two hours", "shorter" relative to previous results), language, genres in/out, year/decade, family-friendly, moods, follow-up detection, compare/watchlist/profile/out-of-scope routing | LLM returns `LLMIntent`; genres/moods/languages are re-validated against KB vocabulary |
| query_planning | builds tool calls: `search_movies`, `find_similar_movies` per anchor, `search_by_actor`, `search_by_genre`, `search_by_mood`, `filter_by_language` | LLM may choose up to 6 calls; names not in the registry are dropped; empty plan -> deterministic planner |
| semantic_retrieval | executes the tool calls (real `StructuredTool.invoke`), records hits with cosine/distance | - |
| metadata_filtering | `verification.violated`: enforces every hard constraint and profile exclusions (watched, watchlist, disliked, excluded genres, default runtime) | - |
| query_rewrite | if fewer than 3 pass and loops < 2: wider k (30, then whole KB), rewritten queries, runtime/genre metadata tools | LLM proposes 2 rewrites |
| recommendation_reranking | `ranking.rank`: hybrid score + MMR | - |
| evidence_verification | independent re-check of each pick (exists in KB, constraints vs metadata, per-check pass/fail/detail) | - |
| response_generation | explanation cards (`explain.py`), limitations, notes; template intro | LLM intro; rejected if it names a KB film that is not recommended |
| limitation_response | diagnoses which single constraint, if relaxed, frees most films | - |
| user_preference_update | saves conversation context (constraints, anchors, last ids); produces *suggestions* only (never edits the profile) | - |
Edges: intent -> planning or special_response; filtering -> reranking / rewrite / limitation; verification -> response / limitation. `recursion_limit` = 40 and `MAX_RETRIEVAL_LOOPS` = 2 bound execution.

## 3. Tools (`tools.py`)
`search_movies, search_by_genre, search_by_actor, find_similar_movies, filter_by_runtime, filter_by_language, get_movie_details, search_by_mood, get_watchlist, get_user_preferences` - LangChain `StructuredTool`s bound to a per-request `ToolContext(db, vectorstore, store, profile_id)`. The planner uses the first eight for retrieval; the last two read profile data.

## 4. Ranking score
`score = sum(weight_i * component_i)` with weights in `ranking.WEIGHTS`: semantic 0.50, mood 0.18, actor 0.15, anchor-genre overlap 0.07, preferred genre 0.08, like affinity 0.10, novelty 0.04, avoided mood -0.10, dislike penalty -0.15. Semantic similarity is cosine to the query (40%) and to anchor film(s) (60%), min-max normalised within the candidate pool. Personalization components are zero when personalization is off. Final list: MMR with lambda 0.75 using embedding similarity. The weights are hand-chosen, not learned; the score is not a probability.

## 5. How decisions adapt
- Follow-ups merge new constraints into the stored conversation state (`conversations.state`): "shorter" = at most (median runtime of the previous results - 1); "less intense" = intensity cap from the previous median; "what about animated" replaces the genre filter and keeps anchors/moods.
- Profile: dislikes/watched/watchlist are hard exclusions (configurable), preferred genres and liked films raise the score, dislikes lower similar films.
- Too few results: widen retrieval; still none: say so and name the binding constraint.

## 6. What makes it agentic (vs ordinary RAG)
Multi-step planning with tools, conditional control flow that reacts to intermediate results (rewrite loop, limitation branch, verifier branch), persistent conversation state, separation of hard/soft constraints, explicit verification before answering, and a trace of every executed node. In offline mode the per-node decisions are rules; in live mode intent/plan/rewrite/response text come from an LLM while filtering, ranking and verification stay deterministic by design (so constraints cannot be hallucinated away).

## 7. Reliability and safety
Pydantic validation of API input and LLM output; LLM timeout 30 s, 1 retry, 429 handling, response cache; failures are reported (`mode.degraded`), never silently replaced. Parameterised SQL; HTML is rendered by React (escaped); CORS limited to local origins; poster endpoint only accepts known movie ids; keys only from backend env.

## 8. Known gaps
Live mode untested against a real API; rule-based NLU is brittle on unusual phrasing; editorial metadata is approximate.
