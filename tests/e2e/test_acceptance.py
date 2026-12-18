"""16-step acceptance flow for CineMind 2.0. Media modes: no key + no snapshot => honest unavailable states; no key + committed snapshot (default clone) => cached TMDB media; live key => live media. Requires the app on 3103/8103."""
import re
from playwright.sync_api import expect
from test_demo_flow import UI, SHOTS, api, pw, page  # noqa: F401  (shared fixtures)

def test_sixteen_step_acceptance_flow(page):
    st = api("/status"); mode = st["media"]["media_mode"]; keyless = mode == "none"; snap = mode == "snapshot"
    # 1 fresh session -> 2 welcome
    page.goto(UI); expect(page.get_by_test_id("welcome-title")).to_contain_text("film curator")
    expect(page.get_by_test_id("immersive")).to_be_visible(); page.wait_for_timeout(700); page.screenshot(path=str(SHOTS / "welcome_1440.png"))
    page.get_by_test_id("begin").click()
    # 3 four questions, progress indicator, back/next/revise
    expect(page.get_by_test_id("scene-title")).to_contain_text("How are you feeling"); expect(page.get_by_test_id("step-0")).to_have_attribute("aria-current", "step")
    page.get_by_test_id("opt-stressed").click(); page.get_by_test_id("opt-need comfort").click(); page.screenshot(path=str(SHOTS / "q1_1440.png"))
    page.get_by_test_id("next").click(); expect(page.get_by_test_id("scene-title")).to_contain_text("credits roll")
    page.get_by_test_id("opt-comforted").click(); page.get_by_test_id("opt-hopeful").click(); page.get_by_test_id("opt-hopeful").click()   # select + unselect = revise
    page.get_by_test_id("back").click(); expect(page.get_by_test_id("opt-stressed")).to_have_attribute("aria-pressed", "true")        # answers kept on Back
    page.get_by_test_id("next").click(); page.get_by_test_id("next").click(); expect(page.get_by_test_id("scene-title")).to_contain_text("Who's watching")
    page.get_by_test_id("ctx-friends").click(); page.get_by_test_id("opt-no_horror_scares").click(); page.screenshot(path=str(SHOTS / "q3_1440.png"))
    page.get_by_test_id("next").click(); expect(page.get_by_test_id("scene-title")).to_contain_text("time and energy")
    page.get_by_role("radio", name="Under 150").click(); page.screenshot(path=str(SHOTS / "q4_1440.png"))
    page.get_by_test_id("next").click()
    # 4 recommendations (events streamed from the real graph, then the reveal)
    expect(page.get_by_test_id("reveal")).to_be_visible(timeout=60000)
    expect(page.get_by_test_id("top-pick")).to_be_visible(); assert page.get_by_test_id("pick-card").count() >= 3
    secs = {e.get_attribute("data-section") for e in page.get_by_test_id("pick-card").all()}; assert {"comforting", "outside"} <= secs, secs
    expect(page.get_by_test_id("might-not-fit")).to_be_visible(); expect(page.get_by_test_id("why-tonight")).to_contain_text("comforted")
    top = page.get_by_test_id("top-pick").get_attribute("data-movie-id"); other = page.get_by_test_id("pick-card").first.get_attribute("data-movie-id")
    # 5 posters (fallback when no key) with honest labelling
    if keyless:
        assert page.get_by_test_id("poster-real").count() == 0
        expect(page.get_by_test_id("poster-fallback").first).to_have_attribute("aria-label", re.compile("Poster unavailable.*not the official poster"))
    if snap:
        page.wait_for_function("document.querySelectorAll('[data-testid=poster-real]').length >= 3", timeout=15000)
        assert page.get_by_test_id("poster-real").first.get_attribute("src").startswith("https://image.tmdb.org/t/p/")
    page.screenshot(path=str(SHOTS / "reveal_1440.png"), full_page=True)
    # shortlist two + watchlist one while here (steps 10/11 prerequisites)
    page.get_by_test_id(f"shortlist-{top}").first.click(); page.get_by_test_id(f"shortlist-{other}").first.click()
    page.get_by_test_id(f"watchlist-{other}").first.click(); expect(page.get_by_test_id(f"watchlist-{other}").first).to_have_attribute("aria-pressed", "true")
    # 7 trailer theatre from the reveal: honest unavailable state, ESC closes, focus returns
    btn = page.get_by_test_id(f"trailer-{top}").first; btn.click(); expect(page.get_by_test_id("theatre")).to_be_visible()
    if keyless:
        expect(page.get_by_test_id("trailer-unavailable")).to_have_attribute("data-state", "not_configured"); assert page.get_by_test_id("trailer-embed").count() == 0
    else:
        expect(page.get_by_test_id("trailer-embed").or_(page.get_by_test_id("trailer-unavailable"))).to_be_visible(timeout=15000)
        if snap: expect(page.get_by_test_id("trailer-embed")).to_have_attribute("src", re.compile("youtube-nocookie.com/embed/")); expect(page.get_by_test_id("trailer-source")).to_contain_text("Cached (retrieved")
    page.screenshot(path=str(SHOTS / "theatre_1440.png")); page.keyboard.press("Escape"); expect(page.get_by_test_id("theatre")).to_have_count(0)
    # 6 detail page, ratings panel states, 8 DNA
    page.get_by_test_id("top-pick").locator("h2 a").click(); expect(page).to_have_url(re.compile("/movie/" + top))
    panel = page.get_by_test_id("ratings-panel").first; expect(panel).to_be_visible()
    if keyless:
        expect(panel).to_have_attribute("data-state", "not_configured", timeout=10000); expect(page.get_by_test_id("ratings-unconfigured")).to_be_visible()
        expect(page.get_by_test_id("rating-unavailable").filter(has_text="Letterboxd")).to_be_visible(); assert page.get_by_test_id("rating-row").count() == 0
    if snap:
        expect(panel).to_have_attribute("data-state", "resolved", timeout=10000); expect(page.get_by_test_id("media-source")).to_contain_text("Cached (retrieved"); assert page.get_by_test_id("rating-row").count() == 0
        expect(page.get_by_test_id("rating-unavailable").filter(has_text="Letterboxd")).to_be_visible()
    expect(page.get_by_test_id("link-letterboxd")).to_be_visible(); expect(page.get_by_test_id("dna-chart")).to_contain_text("editorial estimate")
    page.screenshot(path=str(SHOTS / "detail_1440.png"), full_page=True)
    # 9 Showdown with the two shortlisted films + vote
    page.get_by_role("link", name=re.compile("^Together")).click(); page.get_by_test_id("tab-showdown").click()
    expect(page.get_by_test_id("showdown-film")).to_have_count(2)
    page.get_by_test_id(f"sd-vote-Me-{top}").click(); page.get_by_test_id(f"sd-vote-Friend-{other}").click(); page.get_by_test_id(f"sd-vote-Me-{top}").click()
    page.get_by_test_id("sd-reveal").click(); expect(page.get_by_test_id("showdown-winner")).to_be_visible(); page.screenshot(path=str(SHOTS / "showdown_1440.png"), full_page=True)
    # 11 journal entry with aftertaste feedback
    page.goto(UI + "/journal?movie=" + top); page.get_by_test_id("rate-5").click(); page.get_by_test_id("feel-comforted").click(); page.get_by_test_id("j-save").click()
    expect(page.get_by_test_id("aftertaste-compare")).to_contain_text("your feedback"); expect(page.get_by_test_id("journal-entry")).to_have_count(1)
    page.screenshot(path=str(SHOTS / "journal_1440.png"), full_page=True)
    # 12 new recommendation reflecting the feedback (returning user: skip the questions)
    page.goto(UI); expect(page.get_by_test_id("reveal")).to_be_visible(timeout=15000)   # previous screening restored
    page.get_by_test_id("replay").click(); page.get_by_test_id("skip-questions").click(); expect(page.get_by_test_id("reveal")).to_be_visible(timeout=60000)
    ids = [e.get_attribute("data-movie-id") for e in page.get_by_test_id("pick-card").all()] + [page.get_by_test_id("top-pick").get_attribute("data-movie-id")]
    assert top not in ids, "a film you just logged as watched must not be recommended again"
    run = page.evaluate("(p) => localStorage.getItem('cm_run_' + p)", page.pid); r = api("/curate/" + run)
    assert r["panel"]["taste"]["journal"] == 1 and any(x["key"] == "feedback" and x["value"] > 0 for c in r["response"]["recommendations"] for x in c["score_breakdown"])
    # 13 agent workflow panel
    page.get_by_test_id("workflow-toggle").click(); wp = page.get_by_test_id("workflow-panel"); expect(wp).to_contain_text("personalization_ranking"); expect(wp).to_contain_text("verification")
    if keyless: expect(wp).to_contain_text("TMDB is not configured")
    if snap: expect(wp).to_contain_text("committed TMDB snapshot")
    page.screenshot(path=str(SHOTS / "workflow_1440.png"), full_page=True)
    assert not [e for e in page.errors if "favicon" not in e], page.errors

def test_mystery_matchmaker_surprise_and_theme(page):
    page.goto(UI + "/surprise"); page.get_by_test_id("mystery-start").click(); expect(page.get_by_test_id("clue")).to_have_count(1)
    page.get_by_test_id("next-clue").click(); expect(page.get_by_test_id("clue")).to_have_count(2); page.get_by_test_id("reveal").click(); expect(page.get_by_test_id("mystery-film")).to_be_visible()
    page.get_by_test_id("tab-anti").click(); page.get_by_test_id("anti-go").click(); expect(page.get_by_test_id("anti-card").first).to_contain_text("departure")
    page.get_by_test_id("tab-double").click(); page.get_by_test_id("preset-date").click(); expect(page.get_by_test_id("pair").first).to_be_visible()
    page.screenshot(path=str(SHOTS / "surprise_1440.png"), full_page=True)
    page.goto(UI + "/together"); page.get_by_test_id("find-match").click(); expect(page.get_by_test_id("match-card").first).to_be_visible(timeout=20000)
    page.get_by_test_id("match-card").first.locator("input[type=checkbox]").first.check(); page.get_by_test_id("reveal-winner").click(); expect(page.get_by_test_id("winner")).to_be_visible()
    page.screenshot(path=str(SHOTS / "matchmaker_1440.png"), full_page=True)
    page.get_by_test_id("theme-toggle").click(); assert page.evaluate("document.documentElement.dataset.theme") == "dark"; page.screenshot(path=str(SHOTS / "theatre_theme_1440.png"))

def test_setup_page_is_honest_and_reduced_motion(pw):
    ctx = pw.new_context(reduced_motion="reduce", viewport={"width": 1440, "height": 900}); pg = ctx.new_page(); pg.goto(UI + "/setup")
    expect(pg.get_by_test_id("setup")).to_contain_text("Get a free TMDB key"); expect(pg.get_by_test_id("tmdb-notice")).to_contain_text("not endorsed or certified by TMDB")
    pg.screenshot(path=str(SHOTS / "setup_1440.png"), full_page=True); ctx.close()
