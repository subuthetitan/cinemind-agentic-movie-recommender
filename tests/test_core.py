import re, pathlib
from app.dataset import MovieDB
from app.nlu import parse_message
from app.models import Constraints
from app.verification import violated

def test_dataset_integrity(svc):
    db = svc.db
    assert len(db.movies) >= 100 and len({m.id for m in db.movies}) == len(db.movies)
    orig = [m for m in db.movies if m.rating_source and "original notebook" in m.rating_source]
    assert len(orig) == 32
    assert len([m for m in db.movies if m.rating is None]) == len(db.movies) - 32      # no invented ratings
    assert all(m.runtime_verified is False and m.runtime_source for m in db.movies)
    assert all(m.synopsis and m.genres and m.cast for m in db.movies)

def test_no_secret_like_strings_in_project():
    root = pathlib.Path(__file__).resolve().parents[1]
    files = list(root.glob("data/*")) + list((root / "backend").rglob("*.py")) + list(root.glob("notebooks/*.ipynb")) + list(root.glob("*.md")) \
        + list(root.glob("docs/*.md")) + list(root.glob("*.example")) + list(root.glob("tests/*.py"))
    pat = re.compile(r"AIza[0-9A-Za-z_\-]{20,}|sk-[A-Za-z0-9]{20,}|(?:api_?key|apikey)\s*[=:]\s*[\"'][0-9a-f]{16,}[\"']", re.I)
    for p in files:
        assert not pat.search(p.read_text(encoding="utf-8", errors="ignore")), p

def test_vectorstore_idempotent(svc):
    n = svc.vs.count(); svc.vs.sync(); svc.vs.sync()
    assert svc.vs.count() == n == len(svc.db.movies)
    ids = svc.vs.col.get(include=[])["ids"]; assert len(ids) == len(set(ids))

def test_persistent_store_no_duplicates(tmp_path, monkeypatch):
    from app import config
    from app.vectorstore import VectorStore
    from app.embeddings import TfidfEmbedder
    monkeypatch.setattr(config, "CHROMA_DIR", tmp_path / "c")
    db = MovieDB(); e = TfidfEmbedder([m.to_text() for m in db.movies])
    a = VectorStore(db, e); assert a.count() == len(db.movies)
    del a
    b = VectorStore(db, e); assert b.count() == len(db.movies) and b.upserted_new == 0

def test_semantic_search_sane(svc):
    top = [i for i, _, _ in svc.vs.search("a funny animated movie the whole family can enjoy", 5)]
    assert any("Animation" in svc.db.get(i).genres for i in top[:3])

def test_nlu_constraints(svc):
    i = parse_message("funny animated movie under two hours, no horror", svc.db, None, {})
    assert i.constraints.runtime_max == 120 and "Animation" in i.constraints.include_genres and "Horror" in i.constraints.exclude_genres and "funny" in i.soft_moods
    i = parse_message("Something like Interstellar, but more hopeful", svc.db, None, {})
    assert i.anchors == ["interstellar-2014"] and "hopeful" in i.soft_moods
    assert parse_message("what is the news today?", svc.db, None, {}).kind == "out_of_scope"
    assert parse_message("compare Inception and Interstellar", svc.db, None, {}).kind == "compare"
    assert parse_message("Korean thriller", svc.db, None, {}).constraints.languages == ["Korean"]

def test_nlu_followups(svc):
    prev = {"last_rec_ids": ["the-martian-2015", "contact-1997", "arrival-2016"], "constraints": {}, "soft_moods": ["hopeful"], "anchors": ["interstellar-2014"], "semantic_query": "hopeful"}
    s = parse_message("something shorter", svc.db, prev, {}); assert s.is_followup and s.constraints.runtime_max and "shorter" in " ".join(s.interpretations)
    a = parse_message("what about animated", svc.db, prev, {}); assert a.constraints.include_genres == ["Animation"] and "hopeful" in a.soft_moods
    l = parse_message("less intense", svc.db, prev, {}); assert l.constraints.intensity_max
    assert parse_message("remove films I've watched", svc.db, prev, {}).constraints.exclude_watched is True

def test_violated_checks(svc):
    m = svc.db.get("interstellar-2014")
    assert violated(m, Constraints(runtime_max=120), {}, False, {})
    assert not violated(m, Constraints(runtime_max=200), {}, False, {})
    assert violated(m, Constraints(languages=["Hindi"]), {}, False, {})

def test_tools_are_langchain_tools(svc):
    from app.tools import build_tools, ToolContext
    t = build_tools(ToolContext(svc.db, svc.vs, svc.store, "demo"))
    assert set(t) >= {"search_movies", "search_by_genre", "search_by_actor", "find_similar_movies", "filter_by_runtime", "filter_by_language", "get_movie_details", "search_by_mood", "get_watchlist", "get_user_preferences"}
    out = t["find_similar_movies"].invoke({"movie": "Interstellar", "k": 3})
    assert len(out["hits"]) == 3 and all(h["id"] != "interstellar-2014" for h in out["hits"])
    assert t["search_by_actor"].invoke({"actor": "Tom Hanks"})["hits"]
