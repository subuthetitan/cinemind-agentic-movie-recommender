"""Browser E2E of the mandatory demo flow. Requires the app running (RUN.bat nobrowser) on 3103/8103.
Run:  .venv\\Scripts\\python -m pytest tests/e2e -q -p no:cacheprovider"""
import json, re, urllib.request
from pathlib import Path
import pytest
from playwright.sync_api import sync_playwright, expect

UI = "http://127.0.0.1:3103"
SHOTS = Path(__file__).parent / "screens"; SHOTS.mkdir(exist_ok=True)

def api(path, method="GET", body=None):
    req = urllib.request.Request(UI + "/api" + path, method=method, data=json.dumps(body).encode() if body else None, headers={"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=60))

@pytest.fixture(scope="module")
def pw():
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()

@pytest.fixture()
def page(pw):
    pid = api("/profiles", "POST", {"name": "e2e-viewer"})["id"]
    ctx = pw.new_context(viewport={"width": 1440, "height": 900})
    ctx.add_init_script(f"localStorage.setItem('cm_profile','{pid}')")
    pg = ctx.new_page(); pg.pid = pid
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e))); pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    pg.errors = errors
    yield pg
    ctx.close()

def titles(page): return page.locator("[data-testid=rec-card] h3").all_inner_texts()

def test_mandatory_demo_flow(page):
    # 1 open
    page.goto(UI + "/ask"); expect(page.get_by_test_id("mode-pill")).to_contain_text("Offline demo mode")
    expect(page.locator("h1")).to_contain_text("Find the film")
    # 2 natural-language ask
    page.get_by_test_id("hero-input").fill("Something like Interstellar, but more hopeful"); page.get_by_test_id("hero-input").press("Enter")
    # 3 relevant results
    page.wait_for_selector("[data-testid=rec-card]", timeout=60000)
    first_titles = titles(page); assert len(first_titles) >= 3 and "The Martian" in first_titles[:3], first_titles
    assert "Interstellar" not in first_titles
    # 4 reasons
    expect(page.get_by_test_id("why-list").first).to_contain_text("Interstellar")
    expect(page.get_by_test_id("why-panel").first).to_be_visible()
    expect(page.get_by_test_id("why-panel").first).to_contain_text("Ranking score breakdown")
    expect(page.get_by_test_id("offline-banner")).to_be_visible()
    page.screenshot(path=str(SHOTS / "studio_results_1440.png"), full_page=True)
    # 5 inspect real agent graph / tool activity
    page.get_by_test_id("inspect-link").first.click()
    expect(page.get_by_test_id("pipeline")).to_be_visible()
    expect(page.get_by_test_id("activity")).to_contain_text("find_similar_movies")
    expect(page.get_by_test_id("activity")).to_contain_text("evidence_verification")
    assert page.get_by_test_id("gnode-recommendation_reranking").get_attribute("data-visited") == "true"
    assert page.get_by_test_id("gnode-limitation_response").get_attribute("data-visited") == "false"
    expect(page.get_by_test_id("explainer")).to_contain_text("What makes this different from ordinary RAG?")
    run1 = page.url.rsplit("/", 1)[-1]
    page.screenshot(path=str(SHOTS / "inspector_1440.png"), full_page=True)
    # 6 add to watchlist (back in Studio: conversation state is kept across pages)
    page.get_by_role("link", name="Studio").click()
    cards = page.locator("[data-testid=rec-card]"); expect(cards.first).to_be_visible()
    first_id = cards.nth(0).get_attribute("data-movie-id"); second_id = cards.nth(1).get_attribute("data-movie-id")
    page.get_by_test_id(f"watchlist-{first_id}").click()
    expect(page.get_by_test_id(f"watchlist-{first_id}")).to_have_attribute("aria-pressed", "true")
    # 7 set preference / dislike
    page.get_by_test_id(f"dislike-{second_id}").click()
    expect(page.get_by_test_id(f"dislike-{second_id}")).to_have_attribute("aria-pressed", "true")
    page.get_by_role("link", name="Taste").click(); page.get_by_test_id("pref-Drama").click()
    expect(page.get_by_test_id("pref-Drama")).to_have_attribute("aria-pressed", "true")
    # 8 follow-up
    page.get_by_role("link", name="Studio").click()
    n_before = page.locator("[data-testid=rec-card]").count()
    page.get_by_test_id("chat-input").fill("something shorter"); page.get_by_test_id("chat-send").click()
    page.wait_for_function("(n) => document.querySelectorAll('[data-testid=assistant-text]').length >= 2", arg=1, timeout=60000)
    page.wait_for_function("(n) => document.querySelectorAll('[data-testid=rec-card]').length > n", arg=n_before, timeout=60000)
    expect(page.get_by_test_id("notes").last).to_contain_text("shorter")
    # 9 preferences + context influence results (asserted)
    runs = api(f"/runs?profile_id={page.pid}"); latest = api("/runs/" + runs[0]["id"])
    assert latest["intent"]["is_followup"] and latest["intent"]["anchors"] == ["interstellar-2014"], "context (anchor) must survive the follow-up"
    cap = latest["intent"]["constraints"]["runtime_max"]; assert cap
    ids2 = [c["movie"]["id"] for c in latest["response"]["recommendations"]]
    assert ids2 and all(c["movie"]["runtime_min"] <= cap for c in latest["response"]["recommendations"])
    assert first_id not in ids2, "watchlisted film must not be re-recommended"
    assert second_id not in ids2, "disliked film must not be re-recommended"
    assert any(x["key"] == "profile_genre" and x["value"] > 0 for c in latest["response"]["recommendations"] for x in c["score_breakdown"]), "preferred genre must enter the ranking score"
    assert "the-martian-2015" in [c["movie"]["id"] for c in api("/runs/" + run1)["response"]["recommendations"]]
    page.screenshot(path=str(SHOTS / "studio_followup_1440.png"), full_page=True)
    # 10 comparison page
    c2 = page.locator("[data-testid=rec-card]")
    ids = [c2.nth(i).get_attribute("data-movie-id") for i in range(page.locator("[data-testid=rec-card]").count() - len(ids2), page.locator("[data-testid=rec-card]").count())][:2]
    for i in ids: page.get_by_test_id(f"compare-{i}").first.click()
    page.get_by_role("link", name=re.compile("^Compare")).click()
    expect(page.get_by_test_id("compare-result")).to_be_visible(); expect(page.get_by_test_id("compare-result")).to_contain_text("Runtime")
    page.screenshot(path=str(SHOTS / "compare_1440.png"), full_page=True)
    assert not [e for e in page.errors if "favicon" not in e], page.errors

PAGES = ["/", "/ask", "/studio", "/library", "/movie/interstellar-2014", "/watchlist", "/taste", "/compare", "/universe", "/inspector", "/settings", "/setup", "/together", "/surprise", "/journal"]
@pytest.mark.parametrize("size", [(1440, 900), (1024, 700), (390, 844)])
def test_no_horizontal_overflow_and_screenshots(pw, size):
    ctx = pw.new_context(viewport={"width": size[0], "height": size[1]}); pg = ctx.new_page()
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    for path in PAGES:
        pg.goto(UI + path); pg.wait_for_load_state("networkidle"); pg.wait_for_timeout(300)
        over = pg.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
        assert over <= 1, f"horizontal overflow {over}px on {path} at {size}"
        pg.screenshot(path=str(SHOTS / f"{path.strip('/').replace('/', '_') or 'home'}_{size[0]}.png"), full_page=(size[0] == 390))
    assert not errs, errs
    ctx.close()

def test_universe_node_selectable_and_library_filters(pw):
    ctx = pw.new_context(viewport={"width": 1440, "height": 900}); pg = ctx.new_page()
    pg.goto(UI + "/universe"); pg.get_by_test_id("node-inception-2010").click(force=True)
    expect(pg.get_by_test_id("universe-detail")).to_contain_text("Inception")
    expect(pg.get_by_test_id("universe-note")).to_contain_text("Approximate"); expect(pg.get_by_test_id("underexplored")).to_be_visible()
    pg.goto(UI + "/library?genre=Horror"); pg.wait_for_selector("[data-testid=lib-count]")
    assert int(pg.get_by_test_id("lib-count").inner_text().split()[0]) >= 5
    pg.goto(UI + "/library?q=zzzzqqqq"); expect(pg.get_by_text("No films match")).to_be_visible()
    ctx.close()

def test_error_state_when_api_down(pw):
    ctx = pw.new_context(); pg = ctx.new_page()
    pg.route("**/api/**", lambda r: r.abort())
    pg.goto(UI + "/library"); expect(pg.locator("body")).to_contain_text(re.compile("fetch|Failed|error", re.I), timeout=8000)
    ctx.close()
