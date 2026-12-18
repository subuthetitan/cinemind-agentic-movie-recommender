"""Evaluate baseline (semantic-only top-5) vs the enhanced agent pipeline on a small HAND-LABELLED set.
Run from project root:  .venv\\Scripts\\python backend\\scripts\\evaluate.py
Labels were written by hand from general knowledge BEFORE looking at results. The set is small (35 queries); numbers are indicative, not a benchmark."""
import json, os, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
os.environ["OFFLINE_MODE"] = "1"
from app.services import build_services

# (query, [relevant titles], constraint spec)
Q = [
 ("Something like Interstellar, but more hopeful", ["The Martian", "Contact", "Arrival", "Apollo 13", "WALL-E", "Gravity", "Moon"], {}),
 ("a funny animated movie the whole family can enjoy", ["Toy Story", "Finding Nemo", "The Incredibles", "Ratatouille", "Inside Out", "WALL-E", "Up", "Coco"], {"genres": ["Animation"], "family": True}),
 ("movies with Tom Hanks", ["Forrest Gump", "Toy Story", "Saving Private Ryan", "Apollo 13"], {"actor": "Tom Hanks"}),
 ("a mind-bending thriller about dreams or reality", ["Inception", "The Matrix", "Memento", "Eternal Sunshine of the Spotless Mind", "The Truman Show", "Fight Club"], {}),
 ("scary horror movie", ["Get Out", "Alien", "The Shining", "Psycho", "Hereditary", "A Quiet Place", "Train to Busan"], {"genres": ["Horror"]}),
 ("romantic movie under two hours", ["Your Name", "Casablanca", "Before Sunrise", "Eternal Sunshine of the Spotless Mind", "Lost in Translation", "Howl's Moving Castle", "Slumdog Millionaire"], {"runtime_max": 120}),
 ("Korean movies", ["Parasite", "Oldboy", "Train to Busan"], {"language": ["Korean"]}),
 ("Japanese animation", ["Spirited Away", "Your Name", "Princess Mononoke", "My Neighbor Totoro", "Howl's Moving Castle"], {"language": ["Japanese"]}),
 ("inspiring sports story", ["Dangal", "Lagaan", "Rocky"], {}),
 ("feel-good movie about friendship", ["The Intouchables", "3 Idiots", "Little Miss Sunshine", "Toy Story", "Good Will Hunting"], {}),
 ("epic fantasy adventure quest", ["The Lord of the Rings: The Fellowship of the Ring", "Harry Potter and the Philosopher's Stone", "Baahubali: The Beginning", "Princess Mononoke", "The Princess Bride"], {}),
 ("time travel comedy", ["Back to the Future", "Groundhog Day", "Edge of Tomorrow"], {}),
 ("serial killer detective thriller", ["The Silence of the Lambs", "Se7en"], {}),
 ("a whodunit murder mystery", ["Knives Out", "Rear Window"], {}),
 ("movies about space survival", ["The Martian", "Gravity", "Apollo 13", "Interstellar", "Alien", "Moon"], {}),
 ("classic film", ["Casablanca", "Psycho", "Rear Window", "Seven Samurai", "Amadeus", "The Godfather"], {"year_max": 1999}),
 ("dark gritty crime drama about the mafia", ["The Godfather", "Goodfellas", "City of God", "Pulp Fiction"], {}),
 ("uplifting movie about overcoming poverty", ["The Pursuit of Happyness", "Slumdog Millionaire"], {}),
 ("artificial intelligence and robots", ["Ex Machina", "Her", "Blade Runner", "Blade Runner 2049", "WALL-E", "Terminator 2: Judgment Day", "The Matrix"], {}),
 ("animated movie under 100 minutes", ["Toy Story", "The Lion King", "My Neighbor Totoro", "Finding Nemo", "Up", "WALL-E", "Inside Out"], {"genres": ["Animation"], "runtime_max": 100}),
 ("movies about World War II", ["Schindler's List", "Saving Private Ryan", "Life Is Beautiful", "Casablanca"], {}),
 ("something emotional that will make me cry", ["Coco", "Up", "Titanic", "The Notebook", "Life Is Beautiful", "Inside Out"], {}),
 ("stylish heist or con with a twist", ["Inception", "The Grand Budapest Hotel", "The Prestige", "Knives Out"], {}),
 ("Hindi movie", ["3 Idiots", "Dangal", "Lagaan"], {"language": ["Hindi"]}),
 ("action movie with a great chase", ["Mad Max: Fury Road", "Terminator 2: Judgment Day", "Die Hard", "Raiders of the Lost Ark", "The Dark Knight"], {}),
 ("psychological drama about obsession", ["Whiplash", "Fight Club", "The Prestige", "Amadeus"], {}),
 ("cozy comforting movie for a rainy day", ["Paddington", "Paddington 2", "My Neighbor Totoro", "Harry Potter and the Philosopher's Stone", "Before Sunrise", "The Princess Bride", "Amelie"], {}),
 ("movies about music and musicians", ["Whiplash", "La La Land", "Amadeus", "Coco", "Soul"], {}),
 ("foreign language drama", ["Parasite", "The Intouchables", "Life Is Beautiful", "Cinema Paradiso", "City of God", "Pan's Labyrinth"], {"language": "non-English"}),
 ("science fiction under 100 minutes", ["Moon", "Gravity", "A Quiet Place", "WALL-E"], {"genres": ["Sci-Fi"], "runtime_max": 100}),
 ("thriller but no horror", ["Se7en", "The Silence of the Lambs", "Memento", "The Prestige", "Ex Machina", "Parasite", "Oldboy"], {"genres": ["Thriller"], "exclude_genres": ["Horror"]}),
 ("family-friendly adventure", ["Paddington", "Harry Potter and the Philosopher's Stone", "The Princess Bride", "WALL-E", "Finding Nemo", "Up"], {"family": True}),
 ("Leonardo DiCaprio movies", ["Inception", "Titanic"], {"actor": "Leonardo DiCaprio"}),
 ("funny movie from the 1980s", ["Back to the Future", "The Princess Bride"], {"year_min": 1980, "year_max": 1989}),
 ("recent sci-fi", ["Blade Runner 2049", "Dune", "Everything Everywhere All at Once", "Interstellar", "The Martian", "Arrival", "Ex Machina", "Edge of Tomorrow", "Her", "Gravity"], {"genres": ["Sci-Fi"], "year_min": 2010}),
]

def complies(m, sp):
    if "runtime_max" in sp and not (m.runtime_min and m.runtime_min <= sp["runtime_max"]): return False
    if "language" in sp:
        l = sp["language"]
        if l == "non-English":
            if (m.language or "English") == "English": return False
        elif m.language not in l: return False
    if "genres" in sp and not set(sp["genres"]) & set(m.genres): return False
    if "exclude_genres" in sp and set(sp["exclude_genres"]) & set(m.genres): return False
    if sp.get("family") and not m.family_friendly: return False
    if "actor" in sp and not any(sp["actor"] in c for c in m.cast): return False
    if "year_min" in sp and m.year < sp["year_min"]: return False
    if "year_max" in sp and m.year > sp["year_max"]: return False
    return True

def metrics(ids, rel, db):
    top = ids[:5]; hit = any(i in rel for i in top)
    prec = sum(i in rel for i in top) / len(top) if top else 0.0
    rec = sum(i in rel for i in top) / min(5, len(rel))
    rr = next((1 / (k + 1) for k, i in enumerate(top) if i in rel), 0.0)
    return hit, prec, rec, rr

def main():
    s = build_services(store_path=":memory:", persist=False); db = s.db
    by_title = {m.title: m.id for m in db.movies}
    out = dict(baseline=[], enhanced=[], queries=len(Q))
    rows = []
    for q, rel_t, spec in Q:
        rel = {by_title[t] for t in rel_t}                      # KeyError => label typo, fail loudly
        base = [i for i, _, _ in s.vs.search(q, 5)]
        pid = s.store.create_profile("eval")
        r = s.agent.run(pid, q); enh = [c["movie"]["id"] for c in r["response"]["recommendations"]][:5]
        row = dict(query=q, n_relevant=len(rel))
        for name, ids in (("baseline", base), ("enhanced", enh)):
            h, p, rc, rr = metrics(ids, rel, db)
            comp = (sum(complies(db.get(i), spec) for i in ids) / len(ids)) if ids and spec else (1.0 if spec == {} else None)
            if spec and not ids: comp = 1.0                     # returning nothing violates nothing (reported separately as empty)
            row[name] = dict(hit=h, precision=p, recall=rc, rr=rr, compliance=comp, n=len(ids), grounded=all(db.get(i) for i in ids), titles=[db.get(i).title for i in ids])
        rows.append(row)
    def avg(name, key, only_constrained=False):
        v = [r[name][key] for r in rows if r[name][key] is not None and (not only_constrained or Q[rows.index(r)][2])]
        return round(sum(float(x) for x in v) / len(v), 3) if v else None
    summary = {n: dict(hit_at_5=avg(n, "hit"), precision_at_5=avg(n, "precision"), recall_at_5=avg(n, "recall"), mrr=avg(n, "rr"),
                       constraint_compliance=avg(n, "compliance", True), grounded=avg(n, "grounded"),
                       empty_results=sum(1 for r in rows if r[n]["n"] == 0)) for n in ("baseline", "enhanced")}
    n_constrained = sum(1 for _, _, sp in Q if sp)
    # --- follow-up consistency
    fu = []
    def run_seq(pid, msgs):
        cid = None; rs = []
        for m in msgs:
            r = s.agent.run(pid, m, cid); cid = r["conversation_id"]; rs.append(r)
        return rs
    def idsr(r): return [c["movie"]["id"] for c in r["response"]["recommendations"]]
    pid = s.store.create_profile("fu"); r = run_seq(pid, ["Something like Interstellar, but more hopeful", "something shorter"])
    cap = r[1]["intent"]["constraints"]["runtime_max"]
    fu.append(("shorter keeps anchor + enforces runtime", r[1]["intent"]["anchors"] == ["interstellar-2014"] and bool(idsr(r[1])) and all(db.get(i).runtime_min <= cap for i in idsr(r[1]))))
    pid = s.store.create_profile("fu"); r = run_seq(pid, ["a thoughtful science fiction movie", "what about animated"])
    fu.append(("'what about animated' switches genre", bool(idsr(r[1])) and all("Animation" in db.get(i).genres for i in idsr(r[1]))))
    pid = s.store.create_profile("fu"); r = run_seq(pid, ["scary movie", "less intense"])
    cap = r[1]["intent"]["constraints"]["intensity_max"]
    fu.append(("'less intense' lowers intensity cap", cap is not None and all((db.get(i).intensity or 3) <= cap for i in idsr(r[1]))))
    pid = s.store.create_profile("fu"); r0 = s.agent.run(pid, "romantic movie"); w = idsr(r0)[:2]
    for i in w: s.store.set_state(pid, i, "watched")
    r1 = s.agent.run(pid, "remove films I've watched", r0["conversation_id"])
    fu.append(("'remove watched' honours watched list", not set(w) & set(idsr(r1))))
    pid = s.store.create_profile("fu"); r = run_seq(pid, ["movies with Tom Hanks", "something else"])
    fu.append(("'something else' avoids repeats", not set(idsr(r[0])) & set(idsr(r[1]))))
    pid = s.store.create_profile("fu"); r = run_seq(pid, ["funny movie", "under 100 minutes"])
    fu.append(("added runtime keeps earlier mood + enforces cap", bool(idsr(r[1])) and all(db.get(i).runtime_min <= 100 for i in idsr(r[1])) and "funny" in r[1]["intent"]["soft_moods"]))
    # --- watchlist / watched / disliked exclusion
    viol_enh = viol_base = tot = 0
    for q, _, _ in Q[:15]:
        pid = s.store.create_profile("ex"); base = [i for i, _, _ in s.vs.search(q, 5)]
        marks = dict(zip(base[:3], ("watchlist", "watched", "disliked")))
        for i, st in marks.items(): s.store.set_state(pid, i, st)
        enh = idsr(s.agent.run(pid, q)); tot += len(marks)
        viol_enh += len(set(marks) & set(enh)); viol_base += len(set(marks) & set(base))
    res = dict(summary=summary, n_queries=len(Q), n_constrained=n_constrained, followups=[dict(case=c, passed=bool(p)) for c, p in fu],
               followup_pass_rate=round(sum(bool(p) for _, p in fu) / len(fu), 3),
               exclusion=dict(marked=tot, enhanced_violations=viol_enh, baseline_violations=viol_base), rows=rows, embedding=s.vs.embedder.name)
    outp = ROOT / "docs" / "eval_results.json"; outp.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("summary", "n_queries", "n_constrained", "followups", "followup_pass_rate", "exclusion", "embedding")}, indent=1))
    miss = [(r["query"], r["enhanced"]["titles"]) for r in rows if not r["enhanced"]["hit"]]
    print("enhanced misses:", miss)

if __name__ == "__main__":
    main()
