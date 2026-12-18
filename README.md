# CineMind 2.0: an agentic film curator

*Tell it how you feel now and how you want to feel afterwards. A 13-node LangGraph pipeline finds, ranks, verifies and explains the films.*

![CineMind recommendations: sectioned picks with real posters](docs/screenshots/02_recommendations.png)

CineMind started as the *Movie_RAG_LangGraph* workshop notebook and grew into a full-stack application for the Agentic AI course: a FastAPI + LangGraph backend, a Chroma vector store of 105 films, and a React front end. It runs on Windows with two double-clicks and **needs no API key**.

## Problem statement
Plain "embed the question, fetch top-k, ask an LLM" retrieval cannot honour hard limits ("under two and a half hours", "no horror"), cannot tell that a retrieval was weak, ignores what the viewer has already seen and felt, and cannot prove it only recommends films that exist. CineMind treats a recommendation as a multi-step, inspectable decision instead of a single similarity lookup.

## What makes it different
* **Mood and aftertaste are separate questions.** "How do you feel now?" and "How do you want to feel when the credits roll?" drive separate ranking components.
* **Cinematic DNA.** Every film has a nine-dimension profile (humour, suspense, comfort, pacing and so on) derived deterministically from documented editorial tables, and used in ranking.
* **Hard limits are never traded for relevance.** Runtime and content limits are enforced in code; films that suit your taste but break a limit appear in a separate "save for another night" section with the reason.
* **Every explanation is re-verified.** Each claim in a "why" sentence names the dataset field it relies on and is re-checked before it is shown. Each card also lists "reasons it might not fit".
* **Real node events.** The reveal streams what the graph actually did, and the "How we found your movies" panel shows tools called, filters, ranking weights, retries and the trace.
* **Honest media labels.** Offline demo vs Live AI, Live vs Cached vs unavailable are always stated (see below).

## Screenshots (captured from a fresh clone, no API keys)

| | |
|---|---|
| ![Greeting](docs/screenshots/01a_greeting.png) **Immersive greeting** | ![Questionnaire](docs/screenshots/01b_questionnaire_mood.png) **Four-scene questionnaire** |
| ![Detail](docs/screenshots/03_movie_detail.png) **Movie detail with ratings panel** | ![Trailer](docs/screenshots/04_trailer_theatre.png) **Trailer Theatre** |
| ![DNA](docs/screenshots/05_cinematic_dna.png) **Cinematic DNA** | ![How we found](docs/screenshots/10_how_we_found_your_movies.png) **How we found your movies** |
| ![Matchmaker](docs/screenshots/06_matchmaker.png) **Movie Matchmaker** | ![Showdown](docs/screenshots/07_showdown.png) **Trailer Showdown** |
| ![Journal](docs/screenshots/08_journal.png) **Journal with aftertaste feedback** | ![Constellation](docs/screenshots/09_constellation.png) **Taste Constellation** |

## Key features
* Home page questionnaire, streamed recommendation reveal in six sections (perfect match, comforting, outside your comfort zone, hidden gem, also strong, save for another night).
* Movie detail pages, Trailer Theatre, watchlist / "not my vibe" / shortlist.
* Movie Matchmaker (several local viewers, hard exclusions, fairness-aware group score) and Trailer Showdown.
* Mystery Movie Night, Anti-Algorithm, Double Feature Curator.
* Personal journal with an aftertaste engine whose feedback changes later rankings; Taste Constellation (t-SNE map of the real embeddings).
* Version 1 features kept: chat Studio, agent Inspector, Compare, Library, Taste profile, Settings.
* Two clearly separated modes: **Live AI** (Gemini, OpenAI, Anthropic or Ollama, server side) and **Offline demo** (deterministic rules, every simulated output labelled).

## Agentic architecture
```mermaid
flowchart TD
  S([START]) --> O[onboarding_extraction] --> T[taste_profile_retrieval] --> C[constraint_analysis]
  C --> R[semantic_retrieval<br/>LangChain tools + Chroma] --> M[metadata_enrichment] --> H[hard_constraint_validation]
  H --> P[personalization_ranking] --> D[diversity_optimisation] --> V[verification]
  V -->|fewer than 3 verified, loops < 2| F[refine] --> R
  V -->|verified| G[generate_recs]
  V -->|none| L[limitation_response]
  G --> U[update_session]
  L --> U --> E([END])
```
Details of every node, the ranking weights, DNA, the media service, the database schema and the live-versus-offline split are in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

**What is agentic, and what is not.** The control flow (conditional edge, bounded refine loop, verification gate, limitation branch) is real in both modes. In Offline demo mode the decisions inside nodes are rules, not an LLM. In Live AI mode an LLM writes text (curator note, chat intent and rewrite), while filtering, ranking and verification stay deterministic so constraints cannot be hallucinated away.

## Tech stack
Python 3.10+ (tested on 3.13), FastAPI, Pydantic, LangGraph, langchain-core tools, ChromaDB, sentence-transformers `all-MiniLM-L6-v2` (transparent TF-IDF fallback), scikit-learn, SQLite; React 18, TypeScript, Vite, Tailwind 4, self-hosted fonts. No Docker, no database server, no paid service.

## Prerequisites
* Windows 10 or 11
* **Python 3.10 or newer** on PATH (tested with 3.13) from https://www.python.org/downloads/
* **Node.js 20 or newer** (tested with 22) from https://nodejs.org/
* Internet access for the first setup (pip, npm, and a one-time download of the embedding model, about 90 MB) and while using the app (poster images and trailers load from TMDB and YouTube).
* Ports **3103** (UI) and **8103** (API) free.

## Quick start (clone, setup, run)
```
git clone https://github.com/<your-account>/cinemind-agentic-movie-recommender.git
cd cinemind-agentic-movie-recommender
```
1. Double-click **`SETUP.bat`**. It checks Python and Node, creates `.venv`, installs the pinned Python packages, downloads the embedding model, runs `npm ci`, builds the UI and initialises the local database. **The first run installs torch and ChromaDB and downloads the model: expect roughly 5 to 15 minutes.**
2. Double-click **`RUN.bat`**. It starts the API and the UI, waits until both are healthy and opens http://localhost:3103. The first start loads the model and takes up to a minute.
3. Double-click **`STOP.bat`** when finished.

If you skip step 1, `RUN.bat` runs setup automatically.

### Batch files
| File | Purpose |
|---|---|
| `SETUP.bat` | One-time install and build. `SETUP.bat dev` also installs test/notebook tools and Playwright Chromium. `nopause` skips the final wait. |
| `RUN.bat` | Starts backend and frontend, opens the browser. Options: `nobrowser`, `nowait`, `nopause`. If a port is busy it says so and does not touch the other program. |
| `STOP.bat` | Stops only the processes this project started (recorded PIDs, and listeners on 3103/8103 whose command line lives in this folder). |

Logs are in `.run\backend.err.log` and `.run\frontend.err.log`.

### Manual alternative
```
python -m venv .venv
.venv\Scripts\python -m pip install -r backend\requirements.txt
.venv\Scripts\python backend\scripts\warmup.py
cd frontend && npm ci && npm run build && cd ..
.venv\Scripts\python -m uvicorn app.main:app --app-dir backend --port 8103
```
Then open http://localhost:8103 (the API serves the built UI).

## Media, ratings and what needs which key
Everything below works **without any key**; keys only improve it.

| Item | Default after cloning (no key) | With a key |
|---|---|---|
| Posters, backdrops, trailers | Real TMDB posters and official YouTube trailers from the committed snapshot `data/media_snapshot.json`, labelled **`Cached (retrieved 2026-12-18) - TMDB`** | `TMDB_API_KEY` (free): fetched live and cached, labelled `Live - TMDB` |
| IMDb rating, Rotten Tomatoes critics %, Metascore | Row says **needs OMDB_API_KEY** | `OMDB_API_KEY` (free tier) |
| TMDB user score | Not in the snapshot | Shown, labelled "TMDB user score" (never as IMDb) |
| Letterboxd rating | Never available: Letterboxd has no open public API. A link to the film's Letterboxd page is shown. | same |
| Rotten Tomatoes audience score | Never available through a permitted API | same |
| Streaming availability | Not provided. A JustWatch *search* link is shown, labelled unverified. | same |
| AI language understanding | Offline demo (rule-based, labelled) | One LLM key (Gemini, OpenAI, Anthropic) or a local Ollama model enables Live AI |

**About the snapshot.** It was exported once from real TMDB responses (105 of 105 films matched by title and release year, 104 with a trailer) and stores only public identifiers: TMDB and IMDb ids, poster/backdrop path strings, the YouTube trailer key and name, and the retrieval date. It contains no API key. Image URLs hot-link the public TMDB image CDN, and trailers play through `youtube-nocookie.com` with an "open on YouTube" fallback. Trailers and posters may change or disappear upstream over time; use a TMDB key to refresh.

**TMDB attribution.** This product uses the TMDB API but is not endorsed or certified by TMDB. The notice appears in the app (Setup page, film pages, home page). TMDB's branding rules also ask for the official TMDB logo; the logo file is not bundled because TMDB's brand page could not be downloaded automatically. Download it from https://www.themoviedb.org/about/logos-attribution and add it to the footer or Setup page before any public deployment.

## Environment variables
Copy `.env.example` to `.env` (never commit it). All are optional: `GEMINI_API_KEY` (or `GOOGLE_API_KEY`), `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `OLLAMA_MODEL` (+ `OLLAMA_URL`), `LLM_PROVIDER` (force one), model overrides, `TMDB_API_KEY` or `TMDB_READ_ACCESS_TOKEN`, `OMDB_API_KEY`, `OFFLINE_MODE=1`. Keys stay on the server and never reach the browser, the logs or API responses. Restart with `STOP.bat` and `RUN.bat` after editing.

## Example demo workflow
Full script with exact inputs: [docs/DEMO_GUIDE.md](docs/DEMO_GUIDE.md). In short: Begin, then mood "stressed" + "need comfort", aftertaste "comforted" + "hopeful", company "friends" with "No horror / scares", "Under 150" minutes. Open the trailer of the top pick, open "How we found your movies", then try Together (Matchmaker, Showdown), the Journal and the Constellation. In the chat Studio try `Something like Interstellar, but more hopeful`, then `something shorter`.

## Directory structure
```
SETUP.bat  RUN.bat  STOP.bat  launch.ps1  stop.ps1     Windows launchers
backend/app/        FastAPI app, LangGraph curator (curator.py), chat agent (agent.py), media.py, dna.py, matchmaker.py, discovery.py, store.py, ...
backend/scripts/    build_dataset, evaluate, warmup, resolve_media, export_media_snapshot, build_notebook
backend/requirements.txt, requirements-dev.txt
frontend/           React + TypeScript + Vite source and lockfile
data/               movies.json (105 films), media_snapshot.json, original_movies.json, editorial inputs
notebooks/          CineMind_Enhanced_RAG_LangGraph.ipynb (executed offline, outputs kept)
tests/              pytest unit/API tests, tests/e2e Playwright
docs/               ARCHITECTURE, DEMO_GUIDE, DATA_PROVENANCE, EVALUATION, CINEMATIC_DNA, TECHNICAL_EXPLANATION, VIVA_NOTES, media audits, screenshots/
```

## Testing
Verified on this project (Windows, Python 3.13, Node 22):
* `.venv\Scripts\python -m pytest tests --ignore=tests/e2e`: **52 passed**. Includes the snapshot path: file completeness and key-freeness, no-network serving, labels, live-key precedence and fallback, and the API endpoints.
* With the app running: `.venv\Scripts\python -m pytest tests/e2e -p no:cacheprovider` (needs `SETUP.bat dev`): **9 passed** (the 16-step acceptance flow runs against the cached snapshot, plus the original demo-flow and layout tests).
* `npm run build` runs `tsc --noEmit` and the Vite build (part of `SETUP.bat`).
* Retrieval evaluation on 35 hand-labelled queries (offline mode): see [docs/EVALUATION.md](docs/EVALUATION.md). The set is small, labelled by the author, and indicative rather than a benchmark.

## Known limitations
* The library has 105 films. Runtimes, intensity, moods, content descriptors and DNA are **editorial estimates**, not official data. "Hidden gem" is an embedding-distance proxy, not popularity.
* Offline demo mode is rule-based; unusual phrasings in the chat Studio can be misread.
* Live AI mode was exercised only with a fake provider and mocked HTTP in the tests, never against a real LLM API. TMDB was exercised for real once, to create the snapshot; the live TMDB/OMDb code paths are otherwise tested against mocked HTTP.
* The snapshot is a point-in-time copy (2026-12-18). Poster and trailer links can go stale.
* Trailer embedding needs access to youtube-nocookie.com; behind a blocking network the Trailer Theatre shows the YouTube link instead.
* The official TMDB logo is not bundled (see above). Matchmaker and Showdown are local, single-device features. Profiles are a selector, not authentication.
* The first start downloads a 90 MB model; without internet the app falls back to TF-IDF embeddings and says so in Settings.
* `SETUP.bat` and `RUN.bat` are Windows only. The code itself is cross-platform Python and Node.

## Credits and attribution
* Original 32 films, concept and structure: workshop notebook *Movie_RAG_LangGraph* (kumarsirish/agentic-rag-workshop). The 73 additional films, all synopses beyond the notebook, and the editorial metadata were written for this project; see [docs/DATA_PROVENANCE.md](docs/DATA_PROVENANCE.md).
* Posters, trailer references and TMDB/IMDb identifiers: [The Movie Database (TMDB)](https://www.themoviedb.org). This product uses the TMDB API but is not endorsed or certified by TMDB. Poster artwork and trailers belong to their respective rights holders and are referenced, not redistributed. Trailers are served by YouTube.
* Optional ratings: OMDb API. Libraries: FastAPI, LangGraph, LangChain Core, ChromaDB, sentence-transformers (all-MiniLM-L6-v2), scikit-learn, React, Vite, Tailwind CSS, Lucide, Framer Motion; each under its own open-source license.
* Fonts Fraunces, Instrument Sans and Caveat via Fontsource, SIL Open Font License.
* Faculty reference repositories named in the brief were not accessible during development and no code was copied from them.
* Project code: MIT, see [LICENSE](LICENSE). The MIT license does not cover TMDB data, posters or trailers.

## Student information
| | |
|---|---|
| Name | Priyanka Chockalinga Kaviraj |
| USN | 1CR24CS137 |
| Department | Computer Science and Engineering |
| Year / semester | Third year, fifth semester (Section 5B) |
| Institution | CMR Institute of Technology, Bengaluru |
| Subject | Agentic AI, academic year 2026-2027 |
