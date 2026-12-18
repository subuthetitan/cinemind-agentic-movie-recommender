# CineMind 2.0 architecture

This document describes what is implemented in `backend/` and `frontend/`. Anything that is not built is listed under "Not implemented" at the end.

## 1. Components

```mermaid
flowchart LR
  B[Browser<br/>React + Vite build] -->|/api, SSE| API[FastAPI :8103<br/>also serves the built UI]
  UI[vite preview :3103] -->|proxies /api| API
  API --> CUR[Curator<br/>13-node LangGraph]
  API --> AG[Chat agent<br/>11-node LangGraph]
  CUR --> TOOLS[10 LangChain tools]
  AG --> TOOLS
  TOOLS --> CH[(ChromaDB persistent<br/>all-MiniLM-L6-v2 vectors)]
  API --> SQL[(SQLite<br/>profiles, journal, runs, media cache)]
  API --> MED[MediaService]
  MED -->|no key| SNAP[(data/media_snapshot.json)]
  MED -->|TMDB key| TMDB[TMDB API]
  MED -->|OMDb key| OMDB[OMDb API]
  CUR -. live mode only .-> LLM[Gemini / OpenAI / Anthropic / Ollama]
  B -->|image + embed URLs| CDN[image.tmdb.org, youtube-nocookie.com]
```

* `frontend/` is a React 18 + TypeScript + Vite + Tailwind 4 single page app with lazy routes. `SETUP.bat` builds it (`npm ci`, `npm run build`); `RUN.bat` serves it with `vite preview` on 3103 and the API on 8103 (the API also serves the same build).
* `backend/app/` is a FastAPI service. State lives in SQLite (`backend/.runtime/cinemind.db`) and a persistent Chroma collection (`backend/.runtime/chroma`); both are created on first start and are git-ignored.

## 2. Data and retrieval (RAG)

1. `data/movies.json` holds 105 films (32 from the original workshop notebook, 73 editorial additions). `dataset.py` validates each record into a Pydantic `Movie`. Provenance and reliability of every field are in `docs/DATA_PROVENANCE.md`.
2. `embeddings.py` encodes each film's searchable text (title, genres, moods, themes, cast, synopsis, demo review) with `all-MiniLM-L6-v2` (384-d). The model is downloaded once into `.cache/hf` by `SETUP.bat`. If it cannot load, a TF-IDF embedder is used instead and `/api/status` reports the fallback reason (shown on the Settings page).
3. `vectorstore.py` upserts the vectors into a persistent Chroma collection named `movies_<embedder>_<dataset fingerprint>`. Upsert by film id makes restarts idempotent; a changed dataset or embedder creates a new collection, so vectors are never mixed.

## 3. The Curator graph (home page questionnaire)

`curator.py` compiles a LangGraph `StateGraph` with 13 nodes. The API streams the events each node really produced over Server-Sent Events (`POST /api/curate/stream`); nothing is simulated or delayed for effect.

```mermaid
flowchart TD
  S([START]) --> O[onboarding_extraction]
  O --> T[taste_profile_retrieval]
  T --> C[constraint_analysis]
  C --> R[semantic_retrieval]
  R --> M[metadata_enrichment]
  M --> H[hard_constraint_validation]
  H --> P[personalization_ranking]
  P --> D[diversity_optimisation]
  D --> V[verification]
  V -->|fewer than 3 verified, loops < 2| F[refine]
  F --> R
  V -->|verified| G[generate_recs]
  V -->|none| L[limitation_response]
  G --> U[update_session]
  L --> U
  U --> E([END])
```

| Node | What it does |
|---|---|
| onboarding_extraction | Validates the four questionnaire answers (moods, desired aftertaste feelings, company and content limits, time/pacing/intensity/familiar-vs-experimental/surprise). Current **mood** and desired **aftertaste** are separate variables. |
| taste_profile_retrieval | Reads liked / disliked / watched films, preferences and journal entries from SQLite (ignored when personalization is switched off). |
| constraint_analysis | Builds the hard constraints (runtime cap, content limits, excluded genres, watched/disliked ids) and reports how many films each removes. |
| semantic_retrieval | Runs the LangChain tools (`search_movies`, `search_by_mood`, `find_similar_movies`, ...) against Chroma; records the tool calls and hits. |
| metadata_enrichment | Attaches poster/trailer/rating state for the top candidates from `MediaService` (live, cached or snapshot). Skipped, and labelled as skipped, when neither a key nor the snapshot is available. |
| hard_constraint_validation | Keeps films that pass every hard limit; films that fit your taste but break a soft limit (runtime, intensity) are "deferred" for the "save for another night" section. |
| personalization_ranking | Weighted score (see below). |
| diversity_optimisation | Fills the sections *perfect match, comforting, outside your comfort zone, hidden gem, also strong (MMR, lambda 0.75), save for another night*. |
| verification | Re-checks every pick against the dataset (exists, hard limits) and re-verifies each factual claim used in the explanation (mood tag present, runtime value, DNA match, journal entry). |
| refine | If fewer than 3 films survive and fewer than 2 loops have run: widens retrieval (k = 80, then the whole library) and allows +1 intensity with a penalty. Hard limits are never relaxed. Loops are bounded (`MAX_RETRIEVAL_LOOPS = 2`, `recursion_limit = 40`). |
| generate_recs | Builds the explained cards ("why", "reasons it might not fit", score breakdown, DNA, expected aftertaste). In live mode an LLM writes a two-sentence note that is rejected if it names a film that was not recommended. |
| limitation_response | Honest "nothing satisfies this" answer that names the limit that excludes the most films. |
| update_session | Saves the answers for the returning-user flow. The taste profile only changes when the user acts (like, watched, journal). |

### Ranking score (`WEIGHTS` in `curator.py`)
`score = sum(weight * component)` with: DNA match to the desired feeling 0.28, DNA match to the current mood 0.10, editorial tags for the feeling 0.12 and mood 0.05, semantic similarity to the brief 0.15, company fit 0.06, taste history 0.10, past aftertaste feedback 0.07, familiar-vs-experimental dial 0.05, pacing 0.05, penalties: similar to disliked films -0.15, above intensity tolerance -0.10. The weights are hand-chosen, not learned. The score is a ranking score, not a probability. The UI shows every component per film.

### Cinematic DNA (`dna.py`)
Nine dimensions (emotional intensity, humour, intellectual complexity, visual atmosphere, pacing, romance, suspense, comfort, narrative experimentation), each `clip(base + mood + genre + theme + intensity contributions, 0, 1)` from fixed mapping tables (documented in `docs/CINEMATIC_DNA.md`). It is deterministic and labelled in the UI as an editorial estimate derived from the dataset's editorial fields, not a measurement.

## 4. Other features

| Feature | Module | Method |
|---|---|---|
| Movie Matchmaker | `matchmaker.py` | Local multi-viewer. Each viewer's hard exclusions remove films; the group score is `0.50 * min + 0.35 * mean + 0.15 * shared genres` of per-viewer utilities (DNA match 0.55, liked genres 0.25, intensity comfort 0.20); approval vote tally. |
| Trailer Showdown | `routes_v2.py` | Two films side by side with DNA overlay, per-viewer votes and a reveal. |
| Mystery Movie Night | `discovery.py` | Progressive spoiler-free clues; the secret film id stays server-side until reveal. |
| Anti-Algorithm | `discovery.py` | Novelty = 0.30 decade + 0.30 genre + 0.20 international + 0.20 obscurity proxy, relative to your history. |
| Double Feature Curator | `discovery.py` | Six presets, pair search under a runtime budget. |
| Aftertaste engine and Journal | `taste.py`, `store.py` | Editorial estimate vs your own feedback vs interpretation; journal feedback feeds later rankings. |
| Taste Constellation | `projection.py` | t-SNE (cosine, perplexity 12) of the stored embeddings plus KMeans clusters. An approximate projection. |
| Chat Studio, Inspector, Compare, Library | `agent.py` and v1 pages | The v1 11-node chat agent (intent, planning, retrieval, filtering, rewrite loop, reranking with MMR, verification), kept from version 1. |

## 5. Media service (`media.py`)

Posters, trailers and ratings come only from legitimate providers; nothing is scraped, downloaded or invented.

| Source | When | Label shown |
|---|---|---|
| Live TMDB | `TMDB_API_KEY` or `TMDB_READ_ACCESS_TOKEN` set | `Live - TMDB (retrieved <date>)`; results cached in SQLite `media_cache` for 30 days (then `Cached`) |
| **Cached snapshot** | no TMDB key (the default after cloning) | `Cached (retrieved <date>) - TMDB` |
| Nothing | no key and no snapshot entry | "unavailable" states with a Setup link |

* **Snapshot.** `data/media_snapshot.json` stores, per film, only public identifiers: `tmdb_id`, `imdb_id`, poster and backdrop path strings, the chosen YouTube trailer (key, name, type, official flag, language, published date) and the retrieval date. It was exported from a real TMDB run by `backend/scripts/export_media_snapshot.py` (105 of 105 films matched, 104 with a trailer; retrieved 2026-12-18). It contains no API key. Posters are hot-linked from the public TMDB image CDN (`image.tmdb.org`, no key needed). Trailers play through `youtube-nocookie.com` with an external "open on YouTube" fallback.
* A configured TMDB key always wins and refreshes from the live API. If a live call fails the snapshot is served and the error is shown, never swallowed.
* Title + year are verified when resolving (same title with a different year is not accepted; a +/-1 year difference is accepted only on an exact title match and says so).
* **Ratings.** IMDb rating, Rotten Tomatoes critics % and Metascore need `OMDB_API_KEY`; without it they show "needs OMDB_API_KEY". TMDB's user score is labelled as TMDB, never as IMDb. Letterboxd has no open public API and Rotten Tomatoes audience score is not available through a permitted API, so both are "Rating unavailable" with a link. Streaming availability is not provided (a JustWatch search link, labelled unverified).
* Keys are read from the server environment only and never appear in API responses (tested).

## 6. Database schema (SQLite, `store.py`)

`profiles` (id, name, is_demo, personalization, prefs JSON) · `movie_state` (profile, movie, liked/disliked/watched/watchlist) · `conversations`, `messages`, `runs` (agent traces and results) · `journal` (profile, movie, watched_on, rating, feelings, note, reflection, collections) · `onboarding` (questionnaire answers) · `mystery` (secret film per session) · `media_cache` (movie_id, tmdb_id, imdb_id, state, resolved_at, data JSON) · `kv`. All SQL is parameterised. Profiles are a local selector, not authentication. A synthetic "Demo viewer" profile is seeded on first start; no private data ships with the repository.

## 7. Live AI versus offline demo

`llm.py` detects a provider from the environment (Gemini, OpenAI, Anthropic, Ollama; `LLM_PROVIDER` forces one; `OFFLINE_MODE=1` disables). Without a provider the system is in **Offline demo mode**: retrieval, filtering, ranking, verification and graph control flow are real and identical; language understanding in the chat agent is rule-based and the curator's intro is a template, and every response says so. In live mode the LLM only writes text (curator note, chat intent/plan/rewrite/intro); filtering, ranking and verification stay deterministic so constraints cannot be talked away. Calls have a 30 s timeout, one retry and 429 handling; a failure marks the run `degraded` and is shown.

## 8. Error handling and safety

Pydantic validation on every request and on LLM output; unknown tool names from an LLM are dropped; bounded loops; honest limitation responses; parameterised SQL; React escapes rendered text; CORS limited to local origins; secrets only from the backend environment and `.env` (git-ignored).

## 9. Design decisions

* **Verification before explanation.** Each sentence in a "why" cites a dataset field so it can be re-checked; unverifiable facts (runtimes are editorial estimates) are disclosed.
* **Snapshot instead of mocks.** Faculty see real posters and trailers without registering for an API key, and the label states exactly where and when the data came from.
* **No Docker, no paid service.** Everything runs from a local venv and a Vite build.

## 10. Not implemented

Streaming availability data; Letterboxd and Rotten Tomatoes audience ratings; IMDb/RT ratings without an OMDb key; remote multi-user sessions (the Matchmaker is local); authentication; the official TMDB logo asset (must be added manually, see README); live-AI mode has been exercised only against a fake provider and mocked HTTP, not a real LLM API.
