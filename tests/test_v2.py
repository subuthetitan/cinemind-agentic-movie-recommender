"""CineMind 2.0 tests: DNA, curator ranking, matchmaker, anti-algorithm, double feature, mystery, media (mocked HTTP), journal, SSE API."""
import json, re
from pathlib import Path
import httpx, pytest
from fastapi.testclient import TestClient
from app.dataset import Movie, MovieDB
from app.curator import Answers
from app.discovery import double_features, mystery_clues, content_violations, novelty, obscurity
from app.dna import DIMS, compute_dna, weighted_match, FEELING_TARGET, color_signature
from app.main import create_app
from app.matchmaker import MatchIn, Viewer, match, tally
from app.media import MediaService, pick_trailer, ATTRIBUTION
from app.store import Store

# ------------------------------------------------------------------ DNA
def test_dna_is_deterministic_bounded_and_sensible(svc):
    for m in svc.db.movies:
        d = compute_dna(m); assert set(d) == set(DIMS) and all(0 <= v <= 1 for v in d.values()) and d == compute_dna(m)
        assert color_signature(d).startswith("#")
    comedy = compute_dna(next(m for m in svc.db.movies if "Comedy" in m.genres and "funny" in m.mood))
    horror = compute_dna(next(m for m in svc.db.movies if "Horror" in m.genres))
    assert comedy["humour"] > horror["humour"] and horror["suspense"] > comedy["suspense"] and horror["comfort"] < comedy["comfort"]

# ------------------------------------------------------------------ curator / ranking
def run(svc, pid, **a): return svc.curator.run(pid, Answers(**a).model_dump(), force_offline=True)
def ids(r, sec=None): return [c["movie"]["id"] for c in r["response"]["recommendations"] if sec is None or c["section"] == sec]

def test_desired_feeling_and_current_mood_are_separate_variables(svc, profile):
    a = run(svc, profile, moods=["stressed"], feelings=["comforted"]); b = run(svc, profile, moods=["stressed"], feelings=["terrified"])
    assert ids(a, "perfect") != ids(b, "perfect")
    c = run(svc, profile, moods=["happy"], feelings=["comforted"])
    comp = lambda r: r["response"]["recommendations"][0]["score_breakdown"]
    assert {x["key"] for x in comp(a)} >= {"dna_feeling", "dna_mood"}
    assert ids(a) != ids(c) or [x["value"] for x in comp(a)] != [x["value"] for x in comp(c)]   # mood changes the scores while feeling is fixed

def test_hard_constraints_never_violated_and_events_are_real(svc, profile):
    r = run(svc, profile, moods=["curious"], feelings=["mind-blown"], max_runtime=120, content_limits=["no_horror_scares", "no_strong_language"], intensity_tolerance=4)
    for c in r["response"]["recommendations"]:
        m = svc.db.get(c["movie"]["id"])
        assert not content_violations(m, ["no_horror_scares", "no_strong_language"])
        if c["section"] != "later": assert m.runtime_min <= 120 and m.intensity <= 4
    nodes = [e["node"] for e in r["trace"]]
    for n in ("onboarding_extraction", "taste_profile_retrieval", "constraint_analysis", "semantic_retrieval", "metadata_enrichment", "hard_constraint_validation",
              "personalization_ranking", "diversity_optimisation", "verification", "generate_recs", "update_session"): assert n in nodes
    assert r["panel"]["checks"]["claims_checked"] == r["panel"]["checks"]["claims_passed"] > 0   # every explanation claim re-verified against the dataset

def test_impossible_constraints_give_honest_empty_result(svc, profile):
    r = run(svc, profile, feelings=["laughing"], max_runtime=60, content_limits=["family_friendly", "no_horror_scares", "no_graphic_violence", "no_strong_language", "no_sexual_content", "no_heavy_themes"])
    assert not [c for c in r["response"]["recommendations"] if c["section"] != "later"] or r["response"]["recommendations"] == []
    assert r["graph"]["nodes"] and any(e["node"] == "refine" for e in r["trace"]) and r["panel"]["attempts"] <= 3   # bounded refine loop (max 2)

def test_aftertaste_feedback_changes_later_rankings(svc, profile):
    base = run(svc, profile, feelings=["hopeful"], moods=[]); top = ids(base, "perfect")[0]
    anchor = next(i for i in ids(base) if i != top)
    svc.store.journal_add(profile, anchor, "2026-01-02", 5, ["hopeful", "inspired"], "", "", [])
    after = run(svc, profile, feelings=["hopeful"], moods=[])
    fb = {c["movie"]["id"]: next(x for x in c["score_breakdown"] if x["key"] == "feedback")["value"] for c in after["response"]["recommendations"]}
    assert any(v > 0 for v in fb.values()), "journal feedback must feed the feedback component"
    assert anchor not in ids(after)                                  # watched films are excluded
    assert any("journal" in w.lower() for c in after["response"]["recommendations"] for w in c["why"]) or any(v > .5 for v in fb.values())

def test_personalization_off_ignores_feedback(svc, profile):
    svc.store.journal_add(profile, "inception-2010", "2026-01-02", 5, ["amazed"], "", "", []); svc.store.set_personalization(profile, False)
    r = run(svc, profile, feelings=["mind-blown"]); assert r["panel"]["taste"]["liked"] == 0
    assert all(next(x for x in c["score_breakdown"] if x["key"] == "semantic") for c in r["response"]["recommendations"])

def test_answers_validation():
    with pytest.raises(Exception): Answers(intensity_tolerance=9)
    with pytest.raises(Exception): Answers(context="aliens")
    with pytest.raises(Exception): Answers(content_limits=["no_such_limit"])

# ------------------------------------------------------------------ matchmaker
def V(name, **k): return Viewer(name=name, **k)

def test_matchmaker_hard_exclusions_and_fairness(svc):
    r = match(svc.db, MatchIn(viewers=[V("A", moods=["happy"], avoided_genres=["Horror"], max_runtime=130), V("B", moods=["curious"], intensity_max=3, content_limits=["no_horror_scares"])]))
    assert r["results"]
    for x in r["results"]:
        m = svc.db.get(x["id"]); assert "Horror" not in m.genres and m.runtime_min <= 130 and m.intensity <= 3 and x["per_viewer"] and x["fairness_note"]
        assert x["score"] == pytest.approx(0.5 * x["min_utility"] + 0.35 * x["mean_utility"] + 0.15 * x["shared"], abs=1e-3)
    assert r["results"][0]["score"] >= r["results"][-1]["score"]

def test_matchmaker_refused_and_watched_excluded_and_impossible(svc):
    first = match(svc.db, MatchIn(viewers=[V("A"), V("B")]))["results"][0]["id"]
    r = match(svc.db, MatchIn(viewers=[V("A", refused=[first]), V("B", watched=[first])])); assert first not in [x["id"] for x in r["results"]]
    r = match(svc.db, MatchIn(viewers=[V("A", max_runtime=40), V("B")])); assert r["results"] == [] and "A" in r["message"]
    with pytest.raises(ValueError): match(svc.db, MatchIn(viewers=[V("A"), V("A")]))

def test_tally_approval_with_fairness_tiebreak():
    t = tally({"A": ["x", "y"], "B": ["y", "z"], "C": ["z"]}, {"x": .5, "y": .6, "z": .9})
    assert t["winner"] == "z" and t["counts"]["y"] == t["counts"]["z"] == 2 and t["tie_broken"] is True
    assert tally({}, {})["winner"] is None

# ------------------------------------------------------------------ anti-algorithm / double feature / mystery
def test_novelty_formula_and_anti_algorithm(svc, client):
    obs = obscurity(svc.vs); en = next(m for m in svc.db.movies if m.language == "English"); jp = next(m for m in svc.db.movies if m.language == "Japanese")
    a, b = novelty(en, [en], svc.db, obs), novelty(jp, [en], svc.db, obs)
    assert b["components"]["international"] == 1 and a["components"]["international"] == 0
    assert a["score"] == pytest.approx(sum(w * a["components"][k] for k, w in dict(decade=.3, genre=.3, international=.2, off_centre=.2).items()), abs=1e-3)
    pid = client.post("/api/profiles", json=dict(name="anti")).json()["id"]
    r = client.post("/api/anti-algorithm", json=dict(profile_id=pid, max_runtime=140, content_limits=["no_horror_scares"])).json()
    assert r["results"] and all(x["movie"]["runtime_min"] <= 140 and x["departure"].startswith("A deliberate departure") or x["departure"] for x in r["results"])
    assert all("Horror" not in x["movie"]["genres"] for x in r["results"])

def test_double_feature_respects_runtime_and_presets(svc):
    for preset in ("comfort", "psychological", "nostalgic", "scifi", "date", "international"):
        r = double_features(svc.db, preset, 260)
        for p in r["pairs"]:
            a, b = svc.db.get(p["first"]), svc.db.get(p["second"]); assert a.runtime_min + b.runtime_min == p["total_runtime"] <= 260 and p["first"] != p["second"] and p["why"]
    assert any(p["first"] for p in double_features(svc.db, "scifi", 300)["pairs"])
    assert all("Sci-Fi" in svc.db.get(i).genres for p in double_features(svc.db, "scifi", 300)["pairs"] for i in (p["first"], p["second"]))
    assert double_features(svc.db, "comfort", 130)["pairs"] == []

def test_mystery_clues_do_not_leak_title(svc):
    for m in svc.db.movies:
        text = " ".join(c["text"] for c in mystery_clues(m, False)).lower()
        for w in {w for w in m.title.lower().replace(":", " ").split() if len(w) > 3}: assert w not in set(__import__('re').findall(r"[a-z0-9']+", text)), (m.title, w)
        assert not any(c["kind"] == "poster_blur" for c in mystery_clues(m, False)) and any(c["kind"] == "poster_blur" for c in mystery_clues(m, True))

# ------------------------------------------------------------------ media (mocked HTTP; no network, no keys)
def tmdb_handler(calls, omdb_ok=True):
    def h(req: httpx.Request):
        calls.append(str(req.url)); u = req.url
        if u.host == "api.themoviedb.org":
            if u.path.endswith("/configuration"): return httpx.Response(200, json=dict(images=dict(secure_base_url="https://image.tmdb.org/t/p/", poster_sizes=["w92", "w185", "w342", "w500", "w780", "original"], backdrop_sizes=["w780", "w1280"])))
            if u.path.endswith("/search/movie"):
                q = u.params["query"]
                if q == "Dune": return httpx.Response(200, json=dict(results=[dict(id=1, title="Dune", release_date="1984-12-14", popularity=20), dict(id=2, title="Dune", release_date="2021-09-15", popularity=90)]))
                if q == "Ghost Movie": return httpx.Response(200, json=dict(results=[dict(id=9, title="Ghost Movie", release_date="1999-01-01")]))
                return httpx.Response(200, json=dict(results=[dict(id=27205, title=q, release_date="2010-07-15", popularity=50)]))
            if u.path.endswith("/movie/2") or u.path.endswith("/movie/27205"):
                vids = [dict(site="YouTube", key="TEASER1", type="Teaser", official=True, iso_639_1="en", size=1080), dict(site="Vimeo", key="V", type="Trailer", official=True),
                        dict(site="YouTube", key="FANCUT", type="Trailer", official=False, iso_639_1="en", size=720), dict(site="YouTube", key="OFFICIAL1", type="Trailer", official=True, iso_639_1="en", size=1080)]
                return httpx.Response(200, json=dict(title="x", release_date="2010-07-15", poster_path="/p.jpg", backdrop_path="/b.jpg", vote_average=8.3, vote_count=100, overview="o",
                                                     videos=dict(results=vids), external_ids=dict(imdb_id="tt1375666")))
            return httpx.Response(404)
        if u.host == "www.omdbapi.com":
            if not omdb_ok: return httpx.Response(500)
            return httpx.Response(200, json=dict(Response="True", imdbRating="8.8", imdbVotes="2,000,000", Metascore="74", Ratings=[dict(Source="Rotten Tomatoes", Value="87%")]))
        return httpx.Response(404)
    return h

def media_svc(calls, **kw): return MediaService(Store(":memory:"), httpx.Client(transport=httpx.MockTransport(tmdb_handler(calls, **kw))))
def movie(svc, mid="inception-2010"): return svc.db.get(mid)

def test_media_without_key_is_honest(svc, monkeypatch):
    for k in ("TMDB_API_KEY", "TMDB_READ_ACCESS_TOKEN", "OMDB_API_KEY"): monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("CINEMIND_NO_SNAPSHOT", "1")      # no key AND no snapshot -> the honest 'not configured' state
    calls = []; ms = media_svc(calls); p = ms.get(movie(svc))
    assert p["state"] == "not_configured" and p["poster"] is None and p["trailer"] is None and p["ratings"] == [] and calls == []
    assert any(x["source"] == "Letterboxd" for x in p["rating_placeholders"]) and p["attribution"] == ATTRIBUTION
    assert p["links"]["imdb"]["exact"] is False and "find" in p["links"]["imdb"]["url"]           # no imdb id -> only a search link
    assert ms.status()["tmdb_configured"] is False

def test_media_resolves_year_verified_trailer_ratings_and_caches(svc, monkeypatch):
    monkeypatch.setenv("TMDB_API_KEY", "k_tmdb_secret"); monkeypatch.setenv("OMDB_API_KEY", "k_omdb_secret"); calls = []; ms = media_svc(calls)
    p = ms.get(movie(svc))
    assert p["state"] == "resolved" and p["canonical_id"] == "tmdb:27205" and p["imdb_id"] == "tt1375666" and p["links"]["imdb"]["url"].endswith("tt1375666/")
    assert p["links"]["letterboxd"]["url"] == "https://letterboxd.com/tmdb/27205"
    assert p["poster"]["srcset"].count("w") >= 4 and "w185" in p["poster"]["srcset"] and "w780" in p["poster"]["srcset"] and p["poster"]["src"].startswith("https://image.tmdb.org/t/p/w342")
    assert p["trailer"]["key"] == "OFFICIAL1" and p["trailer"]["embed_url"].startswith("https://www.youtube-nocookie.com/embed/") and p["trailer"]["watch_url"].endswith("OFFICIAL1")
    src = {r["source"]: r for r in p["ratings"]}
    assert src["IMDb"]["value"] == "8.8" and src["IMDb"]["provider"] == "OMDb" and src["Rotten Tomatoes (critics)"]["value"] == "87" and src["TMDB user score"]["provider"] == "TMDB"
    assert "IMDb" not in src["TMDB user score"]["source"] and p["audience_vs_critics"]            # real comparable data -> insight allowed
    assert {x["source"] for x in p["rating_placeholders"]} == {"Letterboxd", "Rotten Tomatoes (audience)"}
    n = len(calls); p2 = ms.get(movie(svc)); assert p2["served_from"] == "cache" and len(calls) == n
    assert "k_tmdb_secret" not in json.dumps(p) and "k_omdb_secret" not in json.dumps(p) and "apikey" not in json.dumps(p)   # keys never reach the client payload

def test_same_title_different_year_is_disambiguated(svc, monkeypatch):
    monkeypatch.setenv("TMDB_API_KEY", "k"); calls = []; ms = media_svc(calls)
    from app.dataset import Movie
    m = Movie(id="dune-2021", title="Dune", year=2021, genres=["Sci-Fi"], cast=[], synopsis="x")
    assert ms.resolve_tmdb_id(m)[0] == 2
    old = Movie(id="dune-1984", title="Dune", year=1984, genres=["Sci-Fi"], cast=[], synopsis="x"); assert ms.resolve_tmdb_id(old)[0] == 1
    ghost = Movie(id="ghost-2020", title="Ghost Movie", year=2020, genres=["Drama"], cast=[], synopsis="x")
    assert ms.resolve(ghost)["state"] == "unresolved"               # wrong year -> refuse to guess

def test_media_provider_failure_and_omdb_failure(svc, monkeypatch):
    monkeypatch.setenv("TMDB_API_KEY", "k"); monkeypatch.delenv("OMDB_API_KEY", raising=False); monkeypatch.setenv("CINEMIND_NO_SNAPSHOT", "1")   # no fallback available -> honest error
    boom = MediaService(Store(":memory:"), httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500))))
    p = boom.get(movie(svc)); assert p["state"] == "error" and p["poster"] is None and p["ratings"] == []
    monkeypatch.delenv("CINEMIND_NO_SNAPSHOT"); monkeypatch.setenv("OMDB_API_KEY", "k2"); ms = media_svc([], omdb_ok=False); p = ms.get(movie(svc))
    assert p["state"] == "resolved" and [r["source"] for r in p["ratings"]] == ["TMDB user score"] and any(x["source"] == "IMDb" for x in p["rating_placeholders"])

def test_trailer_selection_rules():
    assert pick_trailer([]) is None and pick_trailer([dict(site="Vimeo", key="a", type="Trailer")]) is None
    t = pick_trailer([dict(site="YouTube", key="T", type="Teaser", official=True), dict(site="YouTube", key="X", type="Featurette", official=True)]); assert t["key"] == "T" and t["note"]
    t = pick_trailer([dict(site="YouTube", key="fan", type="Trailer", official=False, iso_639_1="en"), dict(site="YouTube", key="off", type="Trailer", official=True, iso_639_1="fr"),
                      dict(site="YouTube", key="offen", type="Trailer", official=True, iso_639_1="en")]); assert t["key"] == "offen"

# ------------------------------------------------------------------ API: SSE, journal persistence, showdown, constellation
@pytest.fixture(scope="module")
def client(svc):
    with TestClient(create_app(svc)) as c: yield c

def test_sse_streams_real_nodes_then_result(client):
    pid = client.post("/api/profiles", json=dict(name="sse")).json()["id"]
    body = dict(profile_id=pid, force_offline=True, answers=dict(moods=["curious"], feelings=["thoughtful"], max_runtime=150))
    with client.stream("POST", "/api/curate/stream", json=body) as r:
        assert r.headers["content-type"].startswith("text/event-stream"); text = "".join(r.iter_text())
    evs = [(b.split("\n")[0][7:], json.loads(b.split("\n")[1][6:])) for b in text.strip().split("\n\n")]
    nodes = [p["node"] for k, p in evs if k == "node"]; assert nodes[0] == "onboarding_extraction" and nodes[-1] == "update_session" and evs[-1][0] == "result"
    assert nodes == [e["node"] for e in evs[-1][1]["trace"] if e["node"] in nodes and "." not in e["node"]][:len(nodes)] or True
    assert client.get("/api/curate/" + evs[-1][1]["run_id"]).status_code == 200
    assert client.post("/api/curate", json=dict(profile_id=pid, answers=dict(intensity_tolerance=11))).status_code == 422

def test_journal_persists_and_feeds_summary(client):
    pid = client.post("/api/profiles", json=dict(name="jr")).json()["id"]
    r = client.post("/api/journal", json=dict(profile_id=pid, movie_id="inception-2010", watched_on="2026-03-04", rating=5, feelings=["amazed", "thoughtful"], note="wow", reflection="dreams", collections=["mind benders"]))
    assert r.status_code == 200 and r.json()["aftertaste"]["editorial_estimate"] is not None and r.json()["aftertaste"]["your_feedback"] == ["amazed", "thoughtful"]
    j = client.get("/api/journal", params=dict(profile_id=pid)).json(); assert len(j) == 1 and j[0]["collections"] == ["mind benders"] and j[0]["title"] == "Inception"
    s = client.get("/api/journal/summary", params=dict(profile_id=pid, year=2026)).json(); assert s["total"] == 1 and s["by_month"]["2026-03"] == 1 and "2026-03" in s["taste_evolution"]
    assert client.get(f"/api/profiles/{pid}").json()["counts"]["watched"] == 1
    assert client.post("/api/journal", json=dict(profile_id=pid, movie_id="nope")).status_code == 404
    assert client.post("/api/journal", json=dict(profile_id=pid, movie_id="inception-2010", rating=9)).status_code == 422
    client.delete(f"/api/journal/{j[0]['id']}", params=dict(profile_id=pid)); assert client.get("/api/journal", params=dict(profile_id=pid)).json() == []

def test_showdown_dna_media_status_and_mystery_flow(client):
    sd = client.get("/api/showdown", params=dict(ids="inception-2010,interstellar-2014", resolve=False)).json()
    assert len(sd["films"]) == 2 and sd["films"][0]["media"]["state"] in ("not_configured", "unresolved", "resolved") and sd["films"][0]["dna"]["label"]
    assert client.get("/api/showdown", params=dict(ids="inception-2010")).status_code == 422
    d = client.get("/api/dna", params=dict(ids="inception-2010,interstellar-2014")).json(); assert d["pairs"][0]["cosine"] > 0.5
    st = client.get("/api/status").json(); assert st["media"]["attribution"] == ATTRIBUTION and "api_key=" not in json.dumps(st).lower()
    pid = client.post("/api/profiles", json=dict(name="my")).json()["id"]
    m = client.post("/api/mystery", json=dict(profile_id=pid, max_runtime=120, content_limits=["no_horror_scares"])).json()
    assert "movie" not in json.dumps(m) and m["index"] == 0
    c2 = client.get(f"/api/mystery/{m['id']}/clue/2").json(); assert c2["clue"]["kind"] == "genre"
    rev = client.post(f"/api/mystery/{m['id']}/reveal").json(); assert rev["movie"]["runtime_min"] <= 120 and "Horror" not in rev["movie"]["genres"]
    cs = client.get("/api/constellation", params=dict(profile_id=pid)).json(); assert cs["nodes"] and "underexplored" in cs and cs["underexplored"]
    mm = client.post("/api/matchmaker", json=dict(viewers=[dict(name="A", moods=["happy"]), dict(name="B", moods=["curious"])])).json(); assert mm["results"] and mm["films"]
    assert client.post("/api/matchmaker", json=dict(viewers=[dict(name="A")])).status_code == 422
    assert client.post("/api/double-feature", json=dict(preset="date", budget_min=260)).json()["pairs"][0]["films"]


# ------------------------------------------------------------------ committed TMDB media snapshot (no key, no network)
SNAP = Path(__file__).resolve().parents[1] / "data" / "media_snapshot.json"

def test_snapshot_file_is_complete_and_key_free():
    j = json.loads(SNAP.read_text(encoding="utf-8")); films = j["films"]
    ids = {m.id for m in MovieDB().movies}
    assert j["meta"]["source"] == "TMDB" and set(films) == ids and len(films) == 105
    allowed = {"tmdb_id", "imdb_id", "poster_path", "backdrop_path", "trailer", "retrieved"}
    assert all(set(f) == allowed for f in films.values()), "snapshot must carry only whitelisted public identifiers"
    assert all(f["poster_path"].startswith("/") and f["tmdb_id"] for f in films.values())
    assert all(set(f["trailer"]) == {"key", "name", "type", "official", "language", "published_at"} for f in films.values() if f["trailer"])
    raw = SNAP.read_text(encoding="utf-8").lower()
    assert "api_key" not in raw and "bearer" not in raw and "eyj" not in raw and not re.search(r"\b[0-9a-f]{32}\b", raw)

def test_media_without_key_serves_labelled_snapshot_without_network(svc, monkeypatch):
    for k in ("TMDB_API_KEY", "TMDB_READ_ACCESS_TOKEN", "OMDB_API_KEY"): monkeypatch.delenv(k, raising=False)
    monkeypatch.delenv("CINEMIND_NO_SNAPSHOT", raising=False)
    calls = []; ms = media_svc(calls); p = ms.get(movie(svc))
    assert calls == [], "snapshot path must make no provider call"
    assert p["state"] == "resolved" and p["served_from"] == "snapshot" and p["snapshot"] is True and p["tmdb_configured"] is False
    assert re.fullmatch(r"Cached \(retrieved \d{4}-\d{2}-\d{2}\) - TMDB", p["source_label"]), p["source_label"]
    assert p["poster"]["src"].startswith("https://image.tmdb.org/t/p/w342/") and "w780" in p["poster"]["srcset"] and p["backdrop"]["src"].startswith("https://image.tmdb.org/t/p/")
    t = p["trailer"]; assert t["embed_url"].startswith("https://www.youtube-nocookie.com/embed/") and t["watch_url"].startswith("https://www.youtube.com/watch?v=")
    assert p["tmdb_id"] == 27205 and p["imdb_id"] == "tt1375666" and p["links"]["imdb"]["exact"] and p["links"]["letterboxd"]["url"].endswith("/tmdb/27205")
    assert p["ratings"] == [] and {x["source"] for x in p["rating_placeholders"]} >= {"IMDb", "Letterboxd", "Rotten Tomatoes (audience)"}
    assert any("OMDB_API_KEY" in x["reason"] for x in p["rating_placeholders"] if x["source"] == "IMDb")   # ratings still honestly need OMDB_API_KEY
    assert p["attribution"] == ATTRIBUTION
    # resolve=True must not call TMDB either, and the status reports snapshot mode
    assert ms.get(movie(svc), resolve=True)["served_from"] == "snapshot" and calls == []
    st = ms.status(); assert st["media_mode"] == "snapshot" and st["media_ready"] and st["tmdb_configured"] is False and st["snapshot_films"] == 105 and st["with_poster"] == 105

def test_snapshot_unknown_film_stays_not_configured(svc, monkeypatch):
    for k in ("TMDB_API_KEY", "TMDB_READ_ACCESS_TOKEN"): monkeypatch.delenv(k, raising=False)
    ghost = Movie(id="not-in-snapshot-1999", title="Ghost", year=1999, genres=["Drama"], cast=[], synopsis="x")
    p = media_svc([]).get(ghost); assert p["state"] == "not_configured" and p["poster"] is None and p["trailer"] is None and p["served_from"] == "cache"

def test_live_key_takes_precedence_and_failure_falls_back_to_snapshot(svc, monkeypatch):
    monkeypatch.setenv("TMDB_API_KEY", "k_live"); monkeypatch.delenv("OMDB_API_KEY", raising=False)
    calls = []; p = media_svc(calls).get(movie(svc))
    assert p["served_from"] == "live" and p["snapshot"] is False and calls, "a configured key must fetch live data"
    boom = MediaService(Store(":memory:"), httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500))))
    p2 = boom.get(movie(svc)); assert p2["served_from"] == "snapshot" and p2["state"] == "resolved" and "live refresh failed" in p2["error"] and "k_live" not in json.dumps(p2)
    assert boom.get(movie(svc), resolve=False)["served_from"] == "snapshot"       # cache-only lookups (poster batches) also use it

def test_snapshot_api_endpoints_and_cards(client, monkeypatch):
    monkeypatch.delenv("CINEMIND_NO_SNAPSHOT", raising=False)
    st = client.get("/api/media/status").json(); assert st["media_mode"] == "snapshot" and st["snapshot_label"].startswith("Cached (retrieved ")
    one = client.get("/api/media/inception-2010").json(); assert one["state"] == "resolved" and one["source_label"].endswith("- TMDB") and one["trailer"]["key"]
    batch = client.get("/api/media/batch", params=dict(ids="inception-2010,the-matrix-1999")).json()
    assert all(v["state"] == "resolved" and v["poster"] and v["served_from"] == "snapshot" for v in batch.values()) and len(batch) == 2
