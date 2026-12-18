"""LangGraph agent for CineMind.

START -> intent_extraction -> (non-recommend intents -> special_response -> END)
      -> query_planning -> semantic_retrieval -> metadata_filtering
      -> [enough -> recommendation_reranking | too few & loops left -> query_rewrite -> semantic_retrieval | none -> limitation_response]
      -> recommendation_reranking -> evidence_verification -> [ok -> response_generation | none -> limitation_response]
      -> user_preference_update -> END
No module-level state: everything per request lives in the graph state / SQLite.
"""
from __future__ import annotations
import operator, time, uuid
from collections import Counter
from typing import Annotated, Any, TypedDict
from langgraph.graph import StateGraph, START, END
from . import config
from .compare import compare_movies
from .dataset import MovieDB
from .explain import build_card
from .llm import LLMClient, LLMError
from .models import Intent, Constraints, LLMIntent, LLMPlan, LLMResponse
from .nlu import parse_message
from .ranking import rank, WEIGHTS, MMR_LAMBDA
from .store import Store
from .tools import ToolContext, build_tools, tool_specs
from .vectorstore import VectorStore
from .verification import violated, verify_movie

class S(TypedDict, total=False):
    message: str; profile_id: str; conversation_id: str; run_id: str
    profile: dict; personalization: bool; states: dict
    mode: str; provider: Any; degraded: list
    conv: dict; intent: Any; plan: list; candidates: dict; retrieval_k: int; loops: int; queries: list
    filtered: list; dropped: dict; selected: list; ranked_all: list; recs: list; response: dict; limitations: list
    trace: Annotated[list, operator.add]; visited: Annotated[list, operator.add]; suggestions: list; verify_dropped: list

class MovieAgent:
    def __init__(self, db: MovieDB, vs: VectorStore, store: Store, llm_factory):
        self.db, self.vs, self.store, self.llm_factory = db, vs, store, llm_factory
        self.graph = self._build()

    # ------------------------------------------------------------ helpers
    def _ev(self, node, status, summary, t0, tool=None, details=None):
        return dict(node=node, status=status, tool=tool, summary=summary, duration_ms=round((time.perf_counter() - t0) * 1000, 1), details=details or {})

    def _llm(self, s) -> LLMClient | None:
        return self.llm_factory() if s.get("mode") == "live" else None

    def _tools(self, s): return build_tools(ToolContext(self.db, self.vs, self.store, s["profile_id"]))

    # ------------------------------------------------------------ nodes
    def intent_extraction(self, s: S):
        t0 = time.perf_counter(); msg = s["message"]; prev = s["conv"]; deg = list(s.get("degraded", [])); trace = []
        intent = None; src = "offline-rules"
        llm = self._llm(s)
        if llm:
            try:
                t1 = time.perf_counter()
                li = llm.complete_json(
                    "You extract movie-request intent. Separate HARD constraints (runtime, language, genres to include/exclude, family-friendly, intensity) from SOFT preferences (moods). "
                    "Resolve follow-ups ('shorter', 'less intense', 'what about animated') using the previous state. kind is one of recommend|compare|watchlist|profile|out_of_scope|chitchat. "
                    f"Allowed genres: {self.db.genres}. Allowed moods: {self.db.moods}. Languages: {self.db.languages}. JSON keys: {list(LLMIntent.model_fields)}.",
                    f"Previous state: {prev}\nUser message: {msg}", LLMIntent)
                intent = self._from_llm_intent(li, msg, prev); src = "live-llm"
                trace.append(self._ev("intent_extraction.llm", "ok", f"{llm.provider} returned a validated intent", t1, tool=f"llm:{llm.provider}"))
            except LLMError as e:
                deg.append(f"intent_extraction: live call failed ({e}); rule-based parsing used instead")
                trace.append(self._ev("intent_extraction.llm", "error", str(e)[:160], t0, tool="llm"))
        if intent is None: intent = parse_message(msg, self.db, prev, s["profile"])
        trace.append(self._ev("intent_extraction", "ok", f"kind={intent.kind}; follow-up={intent.is_followup}; source={src}", t0,
                              details=dict(intent=intent.model_dump(exclude={"raw_query"}))))
        return dict(intent=intent, trace=trace, visited=["intent_extraction"], degraded=deg)

    def _from_llm_intent(self, li: LLMIntent, msg, prev) -> Intent:
        db = self.db
        gmap = {g.lower(): g for g in db.genres}; mood_ok = set(db.moods); lmap = {l.lower(): l for l in db.languages}
        anchors = [m.id for t in li.anchor_titles if (m := db.find_title(t))]
        c = Constraints(runtime_max=li.runtime_max if li.runtime_max and 30 <= li.runtime_max <= 400 else None,
                        runtime_min=li.runtime_min if li.runtime_min and 30 <= li.runtime_min <= 400 else None,
                        languages=[lmap[x.lower()] for x in li.languages if x.lower() in lmap],
                        include_genres=[gmap[x.lower()] for x in li.include_genres if x.lower() in gmap],
                        exclude_genres=[gmap[x.lower()] for x in li.exclude_genres if x.lower() in gmap],
                        family_friendly=li.family_friendly, intensity_max=li.intensity_max if li.intensity_max in range(1, 6) else None,
                        exclude_watched=li.exclude_watched)
        return Intent(kind=li.kind, raw_query=msg, semantic_query=li.semantic_query or msg,
                      anchors=anchors or (prev.get("anchors", []) if li.is_followup else []), compare_ids=anchors, actors=li.actors,
                      soft_moods=[m for m in li.soft_moods if m in mood_ok], avoid_moods=[m for m in li.avoid_moods if m in mood_ok],
                      constraints=c, is_followup=li.is_followup, interpretations=["Intent extracted by the live LLM and validated against the KB vocabulary"], source="live-llm")

    def route_intent(self, s: S): return "query_planning" if s["intent"].kind == "recommend" else "special_response"

    def special_response(self, s: S):
        t0 = time.perf_counter(); it = s["intent"]; prof = s["profile"]; resp = dict(kind=it.kind, recommendations=[], limitations=[], notes=[], comparison=None)
        tag = "Offline demo mode (rule-based, simulated responses)" if s["mode"] == "offline" else "Live AI mode"
        if it.kind == "compare":
            ids = it.compare_ids if len(it.compare_ids) >= 2 else [m.id for m in self.db.find_titles(s["message"])]
            if len(ids) >= 2:
                resp["comparison"] = compare_movies(ids, self.db, self.vs, prof["prefs"], s["personalization"], s["states"])
                resp["intro"] = f"{tag}. Side-by-side comparison of " + " vs ".join(m["title"] for m in resp["comparison"]["movies"]) + " (also available on the Compare page)."
            else: resp["intro"] = "I need two or three movie titles from the knowledge base to compare."
        elif it.kind == "watchlist":
            ids = self.store.ids_with(s["profile_id"], "watchlist")
            resp["recommendations"] = [self._simple_card(i, s) for i in ids if self.db.get(i)]
            resp["intro"] = f"Your watchlist has {len(resp['recommendations'])} film(s)." if ids else "Your watchlist is empty. Add films with the bookmark button."
        elif it.kind == "profile":
            p = prof["prefs"]
            resp["intro"] = (f"Taste profile ({'personalization on' if s['personalization'] else 'personalization OFF'}): preferred genres {p['preferred_genres'] or 'none'}, "
                             f"excluded genres {p['excluded_genres'] or 'none'}, liked {len(self.store.ids_with(s['profile_id'], 'liked'))}, "
                             f"disliked {len(self.store.ids_with(s['profile_id'], 'disliked'))}, watched {len(self.store.ids_with(s['profile_id'], 'watched'))}.")
        elif it.kind == "out_of_scope":
            resp["intro"] = (f"That is outside what I can do. I only recommend and compare the {len(self.db.movies)} films in my knowledge base, and I have no web or news access. "
                             "Try describing a mood, genre, actor or a film you like.")
        else:
            resp["intro"] = "Hello. Tell me what you feel like watching, for example \"something like Interstellar but more hopeful\", \"funny animated movie under 100 minutes\" or \"movies with Tom Hanks\"."
        return dict(response=resp, recs=resp["recommendations"], trace=[self._ev("special_response", "ok", f"handled intent '{it.kind}' without retrieval", t0)], visited=["special_response"])

    def _simple_card(self, mid, s):
        m = self.db.get(mid)
        return dict(movie=m.model_dump(), family_friendly=m.family_friendly, state=s["states"].get(mid, {}), rank=None, score=None, why=["On your watchlist"],
                    matched_preferences=[], potential_mismatches=[], evidence=[dict(type="synopsis", text=m.synopsis)], score_breakdown=[], mmr=None, verification=[])

    def query_planning(self, s: S):
        t0 = time.perf_counter(); it: Intent = s["intent"]; c = it.constraints; K = 10; plan = []; trace = []; deg = list(s.get("degraded", []))
        llm = self._llm(s); tools = self._tools(s)
        if llm:
            try:
                t1 = time.perf_counter()
                lp = llm.complete_json("You plan retrieval for a movie recommender. Choose up to 6 tool calls from the tools below to gather candidates. "
                                       f"Tools: {tool_specs(tools)}. Return JSON {{\"tool_calls\":[{{\"tool\":name,\"args\":{{...}}}}]}}.",
                                       f"Intent: {it.model_dump(exclude={'raw_query'})}", LLMPlan)
                plan = [dict(tool=tc.tool, args=tc.args) for tc in lp.tool_calls if tc.tool in tools and tc.tool not in ("get_watchlist", "get_user_preferences")]
                trace.append(self._ev("query_planning.llm", "ok", f"{llm.provider} chose {len(plan)} tool call(s)", t1, tool=f"llm:{llm.provider}"))
            except LLMError as e:
                deg.append(f"query_planning: live call failed ({e}); deterministic planner used")
                trace.append(self._ev("query_planning.llm", "error", str(e)[:160], t0, tool="llm"))
        if not plan:
            q = " ".join([it.semantic_query] + [f"mood {m}" for m in it.soft_moods]).strip()
            plan.append(dict(tool="search_movies", args=dict(query=q or it.raw_query, k=K)))
            for a in it.anchors: plan.append(dict(tool="find_similar_movies", args=dict(movie=a, k=K)))
            for a in it.actors: plan.append(dict(tool="search_by_actor", args=dict(actor=a)))
            for g in c.include_genres: plan.append(dict(tool="search_by_genre", args=dict(genre=g, k=40)))
            if it.soft_moods: plan.append(dict(tool="search_by_mood", args=dict(moods=it.soft_moods, k=K)))
            for l in c.languages: plan.append(dict(tool="filter_by_language", args=dict(language=l)))
        trace.append(self._ev("query_planning", "ok", f"planned {len(plan)} tool call(s): " + ", ".join(p["tool"] for p in plan), t0, details=dict(plan=plan)))
        return dict(plan=plan, retrieval_k=K, loops=0, candidates={}, queries=[], trace=trace, visited=["query_planning"], degraded=deg)

    def semantic_retrieval(self, s: S):
        tools = self._tools(s); cands = {k: dict(v) for k, v in s.get("candidates", {}).items()}; trace = []; queries = list(s.get("queries", []))
        for call in s["plan"]:
            t0 = time.perf_counter(); name, args = call["tool"], call["args"]
            try:
                out = tools[name].invoke(args)
                hits = [h for h in out.get("hits", []) if self.db.get(h["id"])]
                for h in hits:
                    e = cands.setdefault(h["id"], dict(hits=[]))
                    e["hits"] = e["hits"] + [dict(tool=name, cosine=h.get("cosine"), distance=h.get("distance"), via=h.get("via"))]
                if name in ("search_movies", "find_similar_movies", "search_by_mood"):
                    queries.append(dict(tool=name, args=args, loop=s.get("loops", 0), top=[(h["id"], h.get("cosine"), h.get("distance")) for h in hits[:6]]))
                trace.append(self._ev("semantic_retrieval", "ok", f"{name} -> {len(hits)} hit(s)", t0, tool=name,
                                      details=dict(args=args, n=len(hits), top=[dict(id=h["id"], cosine=h.get("cosine"), distance=h.get("distance")) for h in hits[:5]])))
            except Exception as e:
                trace.append(self._ev("semantic_retrieval", "error", f"{name} failed: {type(e).__name__}: {str(e)[:100]}", t0, tool=name, details=dict(args=args)))
        return dict(candidates=cands, queries=queries, trace=trace, visited=["semantic_retrieval"])

    def metadata_filtering(self, s: S):
        t0 = time.perf_counter(); it = s["intent"]; c = it.constraints; prof = s["profile"]; pers = s["personalization"]
        anchors = set(it.anchors); kept, dropped, reasons = [], {}, Counter()
        for mid in s["candidates"]:
            if mid in anchors:
                dropped[mid] = ["is the anchor film"]; reasons["is the anchor film"] += 1; continue
            v = violated(self.db.get(mid), c, s["states"], pers, prof["prefs"])
            if v:
                dropped[mid] = v
                for x in v: reasons[x.split(" exceeds")[0] if x.startswith("runtime") else x] += 1
            else: kept.append(mid)
        return dict(filtered=kept, dropped=dropped, visited=["metadata_filtering"],
                    trace=[self._ev("metadata_filtering", "ok", f"{len(kept)} of {len(s['candidates'])} candidates pass hard constraints", t0,
                                    details=dict(kept=len(kept), dropped_reasons=dict(reasons)))])

    def route_after_filter(self, s: S):
        n = len(s["filtered"])
        if n >= config.MIN_RESULTS: return "recommendation_reranking"
        if s["loops"] < config.MAX_RETRIEVAL_LOOPS: return "query_rewrite"
        return "recommendation_reranking" if n > 0 else "limitation_response"

    def query_rewrite(self, s: S):
        t0 = time.perf_counter(); it = s["intent"]; c = it.constraints; loops = s["loops"] + 1; trace = []; deg = list(s.get("degraded", []))
        K = 30 if loops == 1 else len(self.db.movies); plan = []; rewrites = []
        llm = self._llm(s)
        if llm:
            try:
                lp = llm.complete_json("Rewrite the movie search query into 2 alternative phrasings that would retrieve more candidates. Return {\"rewrite_queries\": [..]}.",
                                       f"Query: {it.semantic_query}; moods: {it.soft_moods}", LLMPlan)
                rewrites = [q[:200] for q in lp.rewrite_queries[:2]]
                trace.append(self._ev("query_rewrite.llm", "ok", f"{llm.provider} proposed {len(rewrites)} rewrite(s)", t0, tool=f"llm:{llm.provider}"))
            except LLMError as e:
                deg.append(f"query_rewrite: live call failed ({e}); rule-based rewrite used")
                trace.append(self._ev("query_rewrite.llm", "error", str(e)[:160], t0, tool="llm"))
        if not rewrites:
            extra = " ".join(it.soft_moods + [g.lower() for g in c.include_genres])
            anchor_tags = " ".join(t for a in it.anchors if self.db.get(a) for t in self.db.get(a).tags[:3])
            rewrites = [(it.semantic_query + " " + extra).strip() or it.raw_query, (extra + " " + anchor_tags).strip() or it.raw_query]
        for q in rewrites: plan.append(dict(tool="search_movies", args=dict(query=q, k=K)))
        for a in it.anchors: plan.append(dict(tool="find_similar_movies", args=dict(movie=a, k=K)))
        if loops >= 2:
            if c.runtime_max: plan.append(dict(tool="filter_by_runtime", args=dict(max_minutes=c.runtime_max, min_minutes=c.runtime_min or 0)))
            for g in c.include_genres: plan.append(dict(tool="search_by_genre", args=dict(genre=g, k=200)))
        trace.append(self._ev("query_rewrite", "ok", f"loop {loops}/{config.MAX_RETRIEVAL_LOOPS}: too few candidates passed the hard constraints; widening retrieval to k={K} with rewritten queries", t0,
                              details=dict(loop=loops, k=K, rewrites=rewrites)))
        return dict(plan=plan, loops=loops, trace=trace, visited=["query_rewrite"], degraded=deg)

    def recommendation_reranking(self, s: S):
        t0 = time.perf_counter(); it = s["intent"]; prof = s["profile"]
        sel, allr = rank(s["filtered"], it, self.vs, self.db, prof, s["states"], s["personalization"], k=config.TOP_K + 4)
        return dict(selected=sel, ranked_all=allr, visited=["recommendation_reranking"],
                    trace=[self._ev("recommendation_reranking", "ok", f"scored {len(allr)} candidates (hybrid ranking score + MMR lambda={MMR_LAMBDA}); top: " + ", ".join(self.db.get(x['id']).title for x in sel[:3]), t0,
                                    details=dict(weights=WEIGHTS, personalization=s["personalization"]))])

    def evidence_verification(self, s: S):
        t0 = time.perf_counter(); it = s["intent"]; prof = s["profile"]; pers = s["personalization"]; ok, bad = [], []
        order = s["selected"] + [x for x in s["ranked_all"] if x not in s["selected"]]
        for item in order:
            m = self.db.get(item["id"])
            if m is None:
                bad.append(dict(id=item["id"], reason="not in knowledge base")); continue
            v = violated(m, it.constraints, s["states"], pers, prof["prefs"])
            if v:
                bad.append(dict(id=item["id"], reason="; ".join(v))); continue
            item["checks"] = verify_movie(m, it.constraints, s["states"], pers, prof["prefs"]); ok.append(item)
            if len(ok) >= config.TOP_K: break
        return dict(selected=ok, verify_dropped=bad, visited=["evidence_verification"],
                    trace=[self._ev("evidence_verification", "ok" if ok else "failed", f"{len(ok)} verified; {len(bad)} rejected after independent metadata re-check", t0, details=dict(rejected=bad[:10]))])

    def route_after_verify(self, s: S): return "response_generation" if s["selected"] else "limitation_response"

    def response_generation(self, s: S):
        t0 = time.perf_counter(); it = s["intent"]; prof = s["profile"]; pers = s["personalization"]; trace = []; deg = list(s.get("degraded", []))
        cards = [build_card(self.db.get(i["id"]), i, s["candidates"].get(i["id"], {}).get("hits", []), it, prof["prefs"], s["states"], pers, self.db, i.get("checks", [])) for i in s["selected"]]
        limitations = list(s.get("limitations", []))
        n_wide = len(s["filtered"])
        if n_wide < config.MIN_RESULTS:
            limitations.append(f"Only {n_wide} film(s) in the {len(self.db.movies)}-film knowledge base satisfy all your hard constraints, so fewer than {config.MIN_RESULTS} results are shown.")
        if it.constraints.runtime_max or it.constraints.runtime_min: limitations.append("Runtimes are unverified editorial estimates, so runtime filters are approximate.")
        if it.constraints.family_friendly: limitations.append("Family-friendly is derived from editorial content descriptors, not official ratings.")
        offline = s["mode"] == "offline"
        facts = [dict(title=c["movie"]["title"], year=c["movie"]["year"], why=c["why"][:2]) for c in cards]
        intro = None
        llm = self._llm(s)
        if llm:
            try:
                t1 = time.perf_counter()
                r = llm.complete_json("Write a short (max 3 sentences) friendly intro for these recommendations. Mention ONLY titles from the provided facts. Do not invent facts. Return {\"intro\": str}.",
                                      f"User asked: {it.raw_query}\nFacts: {facts}\nInterpretations: {it.interpretations}", LLMResponse)
                allowed = {c["movie"]["id"] for c in cards}
                stray = [m for m in self.db.find_titles(r.intro) if m.id not in allowed]
                if stray:
                    deg.append("response_generation: LLM text mentioned films that were not recommended; discarded and template used")
                    trace.append(self._ev("response_generation.grounding_check", "failed", "LLM intro referenced non-recommended titles: " + ", ".join(m.title for m in stray), t1))
                else:
                    intro = r.intro
                    trace.append(self._ev("response_generation.llm", "ok", f"{llm.provider} wrote the intro; grounding check passed", t1, tool=f"llm:{llm.provider}"))
            except LLMError as e:
                deg.append(f"response_generation: live call failed ({e}); template used")
                trace.append(self._ev("response_generation.llm", "error", str(e)[:160], t0, tool="llm"))
        if intro is None:
            names = ", ".join(c["movie"]["title"] for c in cards[:3])
            intro = f"Here {'is' if len(cards) == 1 else 'are'} {len(cards)} pick{'s' if len(cards) != 1 else ''} for \"{it.raw_query}\": {names}{' and more' if len(cards) > 3 else ''}."
        prefix = "Offline demo mode (rule-based, simulated; no LLM was called). " if offline else ""
        if s["mode"] == "live" and deg: prefix = "Live AI mode with fallbacks (see notes). "
        resp = dict(kind="recommend", intro=prefix + intro, recommendations=cards, limitations=limitations, notes=list(it.interpretations), comparison=None)
        skipped = [i for i, r in s["dropped"].items() if "already on your watchlist" in r or "already watched" in r]
        if skipped: resp["notes"].append(f"{len(skipped)} matching film(s) were skipped because they are watched or already on your watchlist (see Taste Profile settings).")
        dis = [i for i, r in s["dropped"].items() if "you disliked this film" in r]
        if dis: resp["notes"].append(f"{len(dis)} film(s) you disliked were excluded.")
        trace.append(self._ev("response_generation", "ok", f"built {len(cards)} explained recommendation card(s)", t0))
        return dict(response=resp, recs=cards, limitations=limitations, trace=trace, visited=["response_generation"], degraded=deg)

    def limitation_response(self, s: S):
        t0 = time.perf_counter(); it = s["intent"]; c = it.constraints; prof = s["profile"]; pers = s["personalization"]
        diag = []
        fields = {"runtime_max": c.runtime_max, "runtime_min": c.runtime_min, "languages": c.languages or None, "include_genres": c.include_genres or None,
                  "family_friendly": c.family_friendly or None, "intensity_max": c.intensity_max, "year_min": c.year_min, "year_max": c.year_max}
        for f, v in fields.items():
            if v:
                c2 = c.model_copy(update={f: ([] if isinstance(v, list) else (False if isinstance(v, bool) else None))})
                n = sum(1 for m in self.db.movies if not violated(m, c2, s["states"], pers, prof["prefs"]) and m.id not in it.anchors)
                diag.append((n, f, v))
        diag.sort(key=lambda x: -x[0])
        msg = "No film in the knowledge base satisfies all of your hard constraints, so I am not recommending anything rather than guessing."
        lim = [msg]
        if diag and diag[0][0] > 0: lim.append(f"Relaxing '{diag[0][1]}' ({diag[0][2]}) would free {diag[0][0]} film(s).")
        resp = dict(kind="recommend", intro=("Offline demo mode. " if s["mode"] == "offline" else "") + msg, recommendations=[], limitations=lim, notes=list(it.interpretations), comparison=None)
        return dict(response=resp, recs=[], limitations=lim, visited=["limitation_response"],
                    trace=[self._ev("limitation_response", "ok", "insufficient evidence after bounded retrieval loops; explained the limitation honestly", t0, details=dict(diagnosis=diag[:3]))])

    def user_preference_update(self, s: S):
        t0 = time.perf_counter(); it = s["intent"]; conv = dict(s["conv"]); recs = s.get("recs", [])
        conv.update(constraints=it.constraints.model_dump(), soft_moods=it.soft_moods, avoid_moods=it.avoid_moods, anchors=it.anchors, actors=it.actors,
                    semantic_query=it.semantic_query, last_rec_ids=[r["movie"]["id"] for r in recs] or conv.get("last_rec_ids", []))
        hist = list(conv.get("asked_genres", [])) + it.constraints.include_genres; conv["asked_genres"] = hist[-20:]
        sugg = []; prefs = s["profile"]["prefs"]
        for g, n in Counter(hist).items():
            if n >= 2 and g not in prefs["preferred_genres"]: sugg.append(dict(type="add_preferred_genre", value=g, text=f"You asked for {g} {n} times. Add it to your preferred genres?"))
        if it.constraints.runtime_max and not prefs.get("runtime_max"):
            sugg.append(dict(type="set_runtime_max", value=it.constraints.runtime_max, text=f"Save {it.constraints.runtime_max} min as your default maximum runtime?"))
        self.store.save_conv_state(s["conversation_id"], conv)
        return dict(conv=conv, suggestions=sugg[:3], visited=["user_preference_update"],
                    trace=[self._ev("user_preference_update", "ok", "saved conversation context; the explicit taste profile is NEVER changed automatically (suggestions only)", t0, details=dict(suggestions=sugg[:3]))])

    # ------------------------------------------------------------ graph
    def _build(self):
        g = StateGraph(S)
        for n in ("intent_extraction", "special_response", "query_planning", "semantic_retrieval", "metadata_filtering", "query_rewrite",
                  "recommendation_reranking", "evidence_verification", "response_generation", "limitation_response", "user_preference_update"):
            g.add_node(n, getattr(self, n))
        g.add_edge(START, "intent_extraction")
        g.add_conditional_edges("intent_extraction", self.route_intent, ["query_planning", "special_response"])
        g.add_edge("special_response", END)
        g.add_edge("query_planning", "semantic_retrieval"); g.add_edge("semantic_retrieval", "metadata_filtering")
        g.add_conditional_edges("metadata_filtering", self.route_after_filter, ["recommendation_reranking", "query_rewrite", "limitation_response"])
        g.add_edge("query_rewrite", "semantic_retrieval")
        g.add_edge("recommendation_reranking", "evidence_verification")
        g.add_conditional_edges("evidence_verification", self.route_after_verify, ["response_generation", "limitation_response"])
        g.add_edge("response_generation", "user_preference_update"); g.add_edge("limitation_response", "user_preference_update")
        g.add_edge("user_preference_update", END)
        return g.compile()

    GRAPH_EDGES = [("START", "intent_extraction"), ("intent_extraction", "query_planning"), ("intent_extraction", "special_response"), ("special_response", "END"),
                   ("query_planning", "semantic_retrieval"), ("semantic_retrieval", "metadata_filtering"), ("metadata_filtering", "recommendation_reranking"),
                   ("metadata_filtering", "query_rewrite"), ("metadata_filtering", "limitation_response"), ("query_rewrite", "semantic_retrieval"),
                   ("recommendation_reranking", "evidence_verification"), ("evidence_verification", "response_generation"), ("evidence_verification", "limitation_response"),
                   ("response_generation", "user_preference_update"), ("limitation_response", "user_preference_update"), ("user_preference_update", "END")]

    # ------------------------------------------------------------ entry
    def run(self, profile_id: str, message: str, conversation_id: str | None = None, force_offline: bool = False) -> dict:
        profile = self.store.get_profile(profile_id)
        if not profile: raise KeyError("unknown profile")
        if not conversation_id or not self.store.get_conversation(conversation_id): conversation_id = self.store.new_conversation(profile_id)
        conv = self.store.get_conversation(conversation_id)["state"]
        llm = None if force_offline else self.llm_factory()
        pers = profile["personalization"]; run_id = "r_" + uuid.uuid4().hex[:10]
        init: S = dict(message=message, profile_id=profile_id, conversation_id=conversation_id, run_id=run_id, profile=profile, personalization=pers,
                       states=self.store.states(profile_id), mode="live" if llm else "offline", provider=llm.provider if llm else None,
                       degraded=[], conv=conv, trace=[], visited=[], candidates={}, dropped={}, limitations=[])
        t0 = time.perf_counter()
        out = self.graph.invoke(init, config={"recursion_limit": config.RECURSION_LIMIT})
        total = round((time.perf_counter() - t0) * 1000, 1)
        it: Intent = out["intent"]
        selected_ids = {x["id"] for x in out.get("selected", [])}
        rankings = [dict(id=x["id"], title=self.db.get(x["id"]).title, score=x["score"], components=x["components"], cos_query=x["cos_query"], cos_anchor=x["cos_anchor"],
                         selected=x["id"] in selected_ids, mmr=x.get("mmr")) for x in out.get("ranked_all", [])[:15]]
        result = dict(run_id=run_id, conversation_id=conversation_id, message=message, total_ms=total,
                      mode=dict(mode=init["mode"], provider=init["provider"], degraded=out.get("degraded", []),
                                label=("Live AI mode (" + str(init["provider"]) + ")") if init["mode"] == "live" else "Offline demo mode (simulated, rule-based)"),
                      intent=it.model_dump(), response=out["response"], suggestions=out.get("suggestions", []), trace=out["trace"], visited=out["visited"],
                      graph=dict(edges=self.GRAPH_EDGES),
                      retrieval=dict(queries=out.get("queries", []), candidates=len(out.get("candidates", {})), after_filter=len(out.get("filtered", [])), loops=out.get("loops", 0),
                                     dropped_count=len(out.get("dropped", {})), verify_dropped=out.get("verify_dropped", []),
                                     embedding=self.vs.embedder.name, embedding_kind=self.vs.embedder.kind),
                      ranking=dict(weights=WEIGHTS, mmr_lambda=MMR_LAMBDA, items=rankings,
                                   note="Ranking score = weighted sum of components; it is not a probability or predicted rating."))
        self.store.add_message(conversation_id, "user", message, run_id)
        self.store.add_message(conversation_id, "assistant", out["response"]["intro"], run_id)
        self.store.save_run(run_id, conversation_id, profile_id, message, result["trace"], result)
        return result
