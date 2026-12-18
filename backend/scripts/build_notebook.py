"""Builds notebooks/CineMind_Enhanced_RAG_LangGraph.ipynb (then execute with nbconvert)."""
import nbformat as nbf
from pathlib import Path
nb = nbf.v4.new_notebook(); C = []
md = lambda t: C.append(nbf.v4.new_markdown_cell(t)); code = lambda t: C.append(nbf.v4.new_code_cell(t))
md("""# CineMind - Enhanced Agentic RAG with LangGraph
Enhanced, sanitised and Windows-friendly version of the *Movie_RAG_LangGraph* workshop notebook (credit: kumarsirish/agentic-rag-workshop). It uses the project's own backend modules, so what you see here is what the web app runs.

**Mode:** this notebook runs in **OFFLINE DEMO mode** (no API key needed, no LLM calls; understanding and explanations are rule-based and labelled simulated). Retrieval (embeddings + ChromaDB), filtering, ranking and verification are real. Set `GEMINI_API_KEY` / `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` in `.env` (never in a notebook) to switch the web app to live mode.

What changed versus the original: persistent vector store with idempotent upsert, richer schema (runtime, language, moods...), no global state, hard-constraint filtering, hybrid reranking + MMR, evidence verification, bounded rewrite loops, SQLite taste profile, no Colab code and **no embedded API keys**.""")
code("""import os, sys, json
from pathlib import Path
os.environ["OFFLINE_MODE"] = "1"                      # notebook demo runs without any LLM
root = Path.cwd()
while not (root / "backend" / "app").exists() and root != root.parent: root = root.parent
sys.path.insert(0, str(root / "backend"))
from app.services import build_services
svc = build_services(store_path=":memory:", persist=False)
print("Movies:", len(svc.db.movies), "| embedder:", svc.vs.embedder.name, svc.vs.embedder.dim, "dims | vectors in Chroma:", svc.vs.count())""")
md("## 1. The knowledge base\nEach movie is a validated Pydantic record. Runtimes, moods, intensity and content descriptors are **editorial estimates** (unverified); ratings exist only for the 32 original notebook films.")
code("""m = svc.db.get("interstellar-2014"); print(json.dumps(m.model_dump(exclude={"review_demo"}), indent=1)[:900]); print(); print(m.to_text())""")
md("## 2. Embeddings and the vector store\nSame idea as the original notebook: text -> vector -> nearest neighbours. Smaller Chroma distance = closer (cosine distance = 1 - similarity). Calling `sync()` again never creates duplicates.")
code("""for i, cos, dist in svc.vs.search("a funny animated movie the whole family can enjoy", 5):
    print(f"{svc.db.get(i).title:35s} cosine={cos:.3f} distance={dist:.3f}")
n = svc.vs.count(); svc.vs.sync(); print("count before/after re-sync:", n, svc.vs.count())""")
md("## 3. Tools\nThe original notebook had one tool. Now there are ten real LangChain `StructuredTool`s; a deterministic planner calls them offline, an LLM may choose among them in live mode.")
code("""from app.tools import build_tools, ToolContext
tools = build_tools(ToolContext(svc.db, svc.vs, svc.store, "demo"))
for name, t in tools.items(): print(f"{name:22s} args={list(t.args)}")
print(tools["find_similar_movies"].invoke({"movie": "Interstellar", "k": 3}))""")
md("## 4. The agent graph\nNodes: intent extraction -> planning -> retrieval -> metadata filtering -> (rewrite loop, max 2) -> hybrid reranking -> evidence verification -> response -> preference update. Conditional edges decide between re-search, answering, or honestly stating a limitation.")
code("""print(svc.agent.graph.get_graph().draw_mermaid())""")
md("## 5. Run it\nHard constraints (runtime, language, genre filters) are enforced; soft preferences (moods) only influence ranking. Every recommendation carries a score breakdown.")
code("""pid = "demo"
r = svc.agent.run(pid, "Something like Interstellar, but more hopeful")
print(r["response"]["intro"]); print()
for c in r["response"]["recommendations"]:
    print(f"{c['movie']['title']:28s} score={c['score']:.3f}  {c['why'][0]}")
print(); print("Agent events:")
for e in r["trace"]: print(f"  {e['node']:26s} {e['status']:5s} {e['duration_ms']:7.1f} ms  {e['summary'][:90]}")""")
md("### Score breakdown for the top pick (a ranking score, not a probability)")
code("""top = r["response"]["recommendations"][0]
for b in top["score_breakdown"]: print(f"{b['label']:32s} value={b['value']:.3f} x weight={b['weight']:+.2f} = {b['contribution']:+.3f}")
print("potential mismatches:", top["potential_mismatches"])""")
md("## 6. Follow-up, conversation state and personalization\n\"something shorter\" is resolved from the previous results; a dislike and a watchlist entry change what comes back. Conversation ids are unique, so there is no shared global state (a bug in the original notebook).")
code("""r2 = svc.agent.run(pid, "something shorter", r["conversation_id"])
print("Interpretation:", r2["response"]["notes"])
print([ (c["movie"]["title"], c["movie"]["runtime_min"]) for c in r2["response"]["recommendations"] ])
first = r2["response"]["recommendations"][0]["movie"]["id"]
svc.store.set_state(pid, first, "disliked")
r3 = svc.agent.run(pid, "something shorter", r["conversation_id"])
print("disliked film still recommended?", first in [c["movie"]["id"] for c in r3["response"]["recommendations"]])""")
md("## 7. Honest limits: bounded rewrite loops, then a limitation message\nNo Hindi film in the knowledge base is under 100 minutes, so after two widening loops the agent says so instead of guessing.")
code("""r4 = svc.agent.run(pid, "Hindi movie under 100 minutes")
print([e["node"] for e in r4["trace"]]); print(r4["response"]["intro"]); print(r4["response"]["limitations"])""")
md("## 8. Comparison and the evaluation\nRun `python backend/scripts/evaluate.py` from the project root for the baseline-vs-agent evaluation (results in `docs/EVALUATION.md`).")
code("""from app.compare import compare_movies
c = compare_movies(["inception-2010", "interstellar-2014"], svc.db, svc.vs)
for row in c["rows"][:4]: print(row["field"], "|", row["values"])
print(c["similarity"])""")
md("## Simple RAG vs this agent\n| | Simple RAG | Original notebook agent | CineMind agent |\n|---|---|---|---|\n| Retrieval | one top-k | LLM decides, one tool | planned multi-tool, bounded rewrite loops |\n| Limits like runtime | words in query | words in query | hard filters, verified per film |\n| Personalization | none | none | SQLite taste profile + exclusions |\n| Grounding | prompt only | prompt only | KB id check + metadata re-verification |\n| State | none | global `last_found` | per-conversation, per-request |")
nb["cells"] = C; nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
out = Path(__file__).resolve().parents[2] / "notebooks" / "CineMind_Enhanced_RAG_LangGraph.ipynb"
nbf.write(nb, out); print(out)
