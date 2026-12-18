import httpx, json, pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel
from app.agent import MovieAgent
from app.llm import LLMClient, LLMError
from app.models import LLMIntent, LLMPlan, LLMResponse
from app.main import create_app

class FakeLLM:
    provider = "fake"
    def __init__(self, intro=None, fail=None): self.intro, self.fail, self.calls = intro, fail, []
    def complete_json(self, system, user, schema):
        self.calls.append(schema.__name__)
        if self.fail == schema.__name__: raise LLMError("simulated failure")
        if schema is LLMIntent: return LLMIntent(kind="recommend", semantic_query="hopeful space survival", anchor_titles=["Interstellar"], soft_moods=["hopeful"], runtime_max=150, include_genres=["Sci-Fi"])
        if schema is LLMPlan: return LLMPlan(tool_calls=[{"tool": "find_similar_movies", "args": {"movie": "interstellar-2014", "k": 10}}, {"tool": "evil_tool", "args": {}}], rewrite_queries=["space hope"])
        if schema is LLMResponse: return LLMResponse(intro=self.intro or "Picks that keep the wonder of space but feel more hopeful.")

def live_agent(svc, fake): return MovieAgent(svc.db, svc.vs, svc.store, lambda: fake)

def test_live_mode_with_fake_provider(svc, profile):
    fake = FakeLLM(); r = live_agent(svc, fake).run(profile, "Something like Interstellar, but more hopeful")
    assert r["mode"]["mode"] == "live" and r["mode"]["provider"] == "fake" and not r["mode"]["degraded"]
    assert set(fake.calls) >= {"LLMIntent", "LLMPlan", "LLMResponse"}
    ids = [c["movie"]["id"] for c in r["response"]["recommendations"]]
    assert ids and all(svc.db.get(i).runtime_min <= 150 and "Sci-Fi" in svc.db.get(i).genres for i in ids)   # hard constraints from the LLM are still enforced
    assert all(e["tool"] != "evil_tool" for e in r["trace"])                                                 # unknown tool name rejected
    assert "Picks that keep" in r["response"]["intro"]

def test_live_failure_is_reported_not_silent(svc, profile):
    r = live_agent(svc, FakeLLM(fail="LLMIntent")).run(profile, "movies with Tom Hanks")
    assert r["mode"]["degraded"] and "rule-based parsing used" in r["mode"]["degraded"][0]
    assert any(e["status"] == "error" for e in r["trace"])

def test_live_grounding_check_rejects_unrecommended_titles(svc, profile):
    r = live_agent(svc, FakeLLM(intro="You will love The Godfather and Titanic!")).run(profile, "Something like Interstellar, but more hopeful")
    assert "Godfather" not in r["response"]["intro"] and any(e["node"] == "response_generation.grounding_check" for e in r["trace"])

class Strict(BaseModel):
    must: int

def test_llm_client_http_mock(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-real")
    seen = {}
    def handler(req: httpx.Request):
        seen["auth"] = req.headers.get("authorization"); return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps({"intro": "hi"})}}]})
    c = LLMClient("openai", httpx.Client(transport=httpx.MockTransport(handler)))
    assert c.complete_json("s", "u", LLMResponse).intro == "hi" and seen["auth"] == "Bearer sk-test-not-real"
    c.complete_json("s", "u", LLMResponse); assert c.calls == 1                      # second identical call served from cache
    bad = LLMClient("openai", httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json={"choices": [{"message": {"content": "{\"nope\":1}"}}]}))))
    with pytest.raises(LLMError, match="schema"): bad.complete_json("s", "u", Strict)
    rl = LLMClient("openai", httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(429))))
    with pytest.raises(LLMError, match="429|rate"): rl.complete_json("s2", "u2", LLMResponse)

@pytest.fixture(scope="module")
def client(svc):
    with TestClient(create_app(svc)) as c: yield c

def test_api_flow(client):
    assert client.get("/api/health").json()["ok"]
    st = client.get("/api/status").json(); assert st["mode"] == "offline" and "simulated" in st["label"]
    pid = client.post("/api/profiles", json={"name": "api-test"}).json()["id"]
    r = client.post("/api/chat", json={"profile_id": pid, "message": "Something like Interstellar, but more hopeful"}).json()
    rid = r["run_id"]; first = r["response"]["recommendations"][0]["movie"]["id"]
    assert client.get(f"/api/runs/{rid}").json()["run_id"] == rid
    assert client.post(f"/api/movies/{first}/state", json={"profile_id": pid, "state": "watchlist"}).json()["state"]["watchlist"]
    assert [m["id"] for m in client.get(f"/api/watchlist?profile_id={pid}").json()] == [first]
    assert client.patch(f"/api/profiles/{pid}/prefs", json={"preferred_genres": ["Drama", "Bogus"]}).json()["prefs"]["preferred_genres"] == ["Drama"]
    assert client.get("/api/compare?ids=inception-2010,interstellar-2014,arrival-2016").json()["fit"]
    assert len(client.get("/api/universe").json()["nodes"]) == len(client.get("/api/movies?limit=500").json())
    assert client.get("/api/movies?q=hanks").json()
    assert client.get("/api/movies/nope").status_code == 404

def test_api_validation_and_security(client):
    assert client.post("/api/chat", json={"message": ""}).status_code == 422
    assert client.post("/api/chat", json={"message": "x" * 600}).status_code == 422
    assert client.post("/api/chat", json={"profile_id": "nobody", "message": "hi"}).status_code == 404
    assert client.post("/api/movies/up-2009/state", json={"state": "hacked"}).status_code == 422
    assert client.get("/api/poster/..%2F..%2Fetc").status_code == 404
    assert client.get("/api/movies?q=' OR 1=1 --").status_code == 200
    assert client.post("/api/chat", json={"message": "<script>alert(1)</script> movie"}).status_code == 200
    assert client.get("/api/runs/' OR 1=1").status_code == 404

def test_demo_reset_isolated(client):
    pid = client.post("/api/profiles", json={"name": "keepme"}).json()["id"]
    client.post("/api/movies/up-2009/state", json={"profile_id": pid, "state": "liked"})
    client.post("/api/movies/up-2009/state", json={"profile_id": "demo", "state": "liked"})
    assert client.post("/api/demo/reset").json()["ok"]
    assert client.get("/api/watchlist?profile_id=demo&kind=liked").json() == []
    assert len(client.get(f"/api/watchlist?profile_id={pid}&kind=liked").json()) == 1
