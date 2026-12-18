def ids(r): return [c["movie"]["id"] for c in r["response"]["recommendations"]]

def test_main_query_grounded_and_explained(svc, profile):
    r = svc.agent.run(profile, "Something like Interstellar, but more hopeful")
    got = ids(r)
    assert got and all(svc.db.get(i) for i in got) and "interstellar-2014" not in got
    assert r["mode"]["mode"] == "offline" and "Offline" in r["response"]["intro"]
    assert "the-martian-2015" in got[:3]
    c = r["response"]["recommendations"][0]
    assert c["why"] and c["score_breakdown"] and c["evidence"] and "potential_mismatches" in c
    nodes = [e["node"] for e in r["trace"]]
    for n in ("intent_extraction", "query_planning", "semantic_retrieval", "metadata_filtering", "recommendation_reranking", "evidence_verification", "response_generation", "user_preference_update"):
        assert n in nodes
    assert any(e["tool"] == "find_similar_movies" for e in r["trace"])

def test_followup_shorter_respects_constraint(svc, profile):
    r1 = svc.agent.run(profile, "Something like Interstellar, but more hopeful")
    r2 = svc.agent.run(profile, "something shorter", r1["conversation_id"])
    assert r2["intent"]["is_followup"] and r2["intent"]["anchors"] == ["interstellar-2014"]
    cap = r2["intent"]["constraints"]["runtime_max"]; assert cap
    assert ids(r2) and all(svc.db.get(i).runtime_min <= cap for i in ids(r2))

def test_conversations_are_isolated(svc, profile):
    a = svc.agent.run(profile, "funny animated movie under 100 minutes")
    b = svc.agent.run(profile, "something shorter")           # new conversation, no prior state
    assert a["conversation_id"] != b["conversation_id"] and not b["intent"]["is_followup"]

def test_hard_constraints_never_violated(svc, profile):
    for q, chk in [("movie under 100 minutes", lambda m: m.runtime_min <= 100), ("Korean movies", lambda m: m.language == "Korean"),
                   ("family-friendly animated", lambda m: m.family_friendly and "Animation" in m.genres),
                   ("movies with Tom Hanks", lambda m: any("Tom Hanks" in c for c in m.cast)), ("thriller but no horror", lambda m: "Horror" not in m.genres)]:
        r = svc.agent.run(profile, q)
        assert ids(r), q
        assert all(chk(svc.db.get(i)) for i in ids(r)), q

def test_preferences_influence_ranking(svc, profile):
    q = "a thoughtful science fiction movie"
    base = svc.agent.run(profile, q); b = ids(base)
    svc.store.set_state(profile, b[0], "disliked"); svc.store.set_state(profile, b[1], "watched"); svc.store.set_state(profile, b[2], "watchlist")
    svc.store.set_prefs(profile, {"preferred_genres": ["Drama"]})
    after = svc.agent.run(profile, q)
    assert not ({b[0], b[1], b[2]} & set(ids(after)))
    assert any(x["key"] == "profile_genre" and x["value"] > 0 for c in after["response"]["recommendations"] for x in c["score_breakdown"])
    svc.store.set_personalization(profile, False)
    assert ids(svc.agent.run(profile, q)) == b                  # personalization disabled => identical to baseline
    svc.store.reset_personalization(profile); svc.store.set_personalization(profile, True)
    assert ids(svc.agent.run(profile, q)) == b

def test_insufficient_triggers_bounded_rewrite_then_honest_limitation(svc, profile):
    r = svc.agent.run(profile, "Hindi movie under 100 minutes")
    assert ids(r) == [] and r["retrieval"]["loops"] == 2
    assert [e["node"] for e in r["trace"]].count("query_rewrite") == 2 and "limitation_response" in r["visited"]
    assert "No film" in r["response"]["intro"]

def test_language_constraint_with_few_matches(svc, profile):
    r = svc.agent.run(profile, "Hindi drama movie")
    assert ids(r) and all(svc.db.get(i).language == "Hindi" for i in ids(r))

def test_out_of_scope_compare_watchlist(svc, profile):
    assert svc.agent.run(profile, "what is the news today?")["response"]["recommendations"] == []
    c = svc.agent.run(profile, "compare Inception vs Interstellar")["response"]["comparison"]
    assert len(c["movies"]) == 2 and any(r["field"].startswith("Runtime") for r in c["rows"])
    svc.store.set_state(profile, "up-2009", "watchlist")
    assert ids(svc.agent.run(profile, "show my watchlist")) == ["up-2009"]

def test_gibberish_is_grounded_and_bounded(svc, profile):
    r = svc.agent.run(profile, "zzzz qqqq xyzzy")
    assert all(svc.db.get(i) for i in ids(r)) and len(r["trace"]) < 40

def test_mmr_and_score_breakdown(svc, profile):
    r = svc.agent.run(profile, "dark crime story")
    items = [i for i in r["ranking"]["items"] if i["selected"]]
    assert items and all(i["mmr"] for i in items)
    for i in items: assert abs(sum(c["contribution"] for c in i["components"].values()) - i["score"]) < 1e-3
    assert "not a probability" in r["ranking"]["note"]
