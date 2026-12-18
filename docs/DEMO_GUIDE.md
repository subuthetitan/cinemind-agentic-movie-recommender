# Demo guide

About 10 minutes. Start with `SETUP.bat` then `RUN.bat`; the app opens at http://localhost:3103. For a clean start use Settings, "Reset demo data" (profile "Demo viewer (synthetic)").

No keys are needed. In the default state you will see: an amber **Offline demo mode** pill (rule-based language handling, real retrieval/ranking/verification), real posters and trailers from the **cached TMDB snapshot** (labelled `Cached (retrieved 2026-12-18) - TMDB`), and ratings rows that say what they need (for example "needs OMDB_API_KEY").

## 1. The greeting questionnaire (home page)
1. Click **Begin**.
2. Scene 1, "How are you feeling right now?": choose **stressed** and **need comfort**. Next.
3. Scene 2, "How do you want to feel when the credits roll?": choose **comforted** and **hopeful**. Note that current mood and desired aftertaste are different questions. Next, Next.
4. Scene 3, "Who's watching?": choose **friends**, and tick **No horror / scares** under content limits. Next.
5. Scene 4, "time and energy": choose **Under 150** minutes. Next.
6. The screening is built while real LangGraph node events stream in, then revealed in sections: perfect match, comforting, outside your comfort zone, hidden gem, also strong, save for another night.

## 2. Look closer at the recommendations
* Open **Why tonight** and **reasons it might not fit** on the top pick: each reason names the dataset field it relies on and was re-verified.
* Open **How we found your movies** (the workflow toggle): your preferences, the tools that were called, the hard filters and how many films each removed, the ranking weights, attempts, verification counts and the node-by-node trace.
* Click the **trailer** button on a card: Trailer Theatre opens with the YouTube trailer embedded via `youtube-nocookie.com`. If your network blocks YouTube, the dialog keeps the "open it on YouTube" link. Press Escape to close.
* Click the film title for the **movie detail** page: poster, synopsis, ratings panel, Cinematic DNA chart (nine dimensions), expected aftertaste, links to Letterboxd/IMDb/TMDB/JustWatch-search.

## 3. Social and playful features
* **Together** page, Matchmaker: add two viewers with different moods and a hard exclusion for one of them, press **Find a match**, tick candidates and reveal the winner. The group score and every viewer's utility are shown.
* **Together**, Showdown tab: shortlist two films from the screening, vote for each as different viewers, press reveal.
* **Surprise** page: Mystery Movie Night (clues one at a time), Anti-Algorithm (films that depart from your usual taste), Double Feature Curator (presets such as date night).

## 4. Memory
* **Journal**: open it for a film (`/journal?movie=<id>` or "Log in journal" on a detail page), give 5 stars, tick **comforted**, Save. The "aftertaste" comparison shows the editorial estimate against your own feedback. Press the replay button on the home page and skip the questions: the watched film is not recommended again and a "your past aftertaste feedback" component appears in the score breakdown.
* **Universe** page (Taste Constellation): an approximate t-SNE map of the real embeddings, clusters, and under-explored regions.

## 5. Chat Studio (kept from version 1)
Open **Ask** and try exactly:
1. `Something like Interstellar, but more hopeful` (expect The Martian, Contact, WALL-E, Arrival ...), then `something shorter`.
2. `A funny animated movie under 100 minutes for the family`.
3. `Hindi movie under 100 minutes` shows two bounded rewrite loops and then an honest "no film satisfies this" answer that names the limiting constraint.
4. `compare Inception and Interstellar`.

## 6. What to say about limits
* Runtimes, intensity, moods and content descriptors are editorial estimates; "hidden gem" is an embedding-distance proxy, not popularity.
* Without a TMDB key the media comes from a snapshot retrieved on 2026-12-18; add `TMDB_API_KEY` to `.env` to refresh live.
* IMDb and Rotten Tomatoes critics ratings need `OMDB_API_KEY`; Letterboxd and Rotten Tomatoes audience ratings are not available through any permitted public API.
* Live AI mode needs one LLM key; it has been exercised only with a fake provider and mocked HTTP in the test suite.

Stop everything with `STOP.bat`.
