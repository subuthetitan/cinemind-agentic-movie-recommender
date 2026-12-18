"""Build data/movies.json from the original notebook movies + editorial overlay.
Run: python backend/scripts/build_dataset.py"""
import json, re, unicodedata
from pathlib import Path
D = Path(__file__).resolve().parents[2] / "data"

def slug(t):
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")

def descr(s):
    out = []
    for p in [x for x in s.split(";") if x]:
        out.append(p.strip())
    return out

def lst(s): return [x.strip() for x in s.split(";") if x.strip()]

orig = {m["title"]: m for m in json.load(open(D / "original_movies.json", encoding="utf-8"))}
syn = dict(l.rstrip("\n").split("|", 1) for l in open(D / "synopses_extra.txt", encoding="utf-8") if "|" in l)
section = None
movies = []
SRC_ORIG = "Original notebook (Movie_RAG_LangGraph, agentic-rag-workshop); overlay fields are editorial"
SRC_NEW = "Editorial entry added for this project from general knowledge; synopsis written originally"
RT_NOTE = "editorial estimate from general knowledge - unverified"
for line in open(D / "seed_editorial.txt", encoding="utf-8"):
    line = line.rstrip("\n")
    if not line or line.startswith("#"): continue
    if line.startswith("@"): section = line[1:]; continue
    f = line.split("|")
    if section == "ORIG":
        title, lang, rt, inten, moods, tags, desc = f[:7]
        o = orig[title]
        m = dict(title=title, year=o["year"], genres=lst(o["genre"].replace(",", ";")), cast=lst(o["cast"].replace(",", ";")),
                 synopsis=o["overview"], language=lang, rating=o["rating"], rating_source="original notebook, approximate demo value",
                 review_demo=o["review"], source=SRC_ORIG)
    else:
        title, year, genres, cast, lang, rt, inten, moods, tags, desc = f[:10]
        synopsis = f[10] if len(f) > 10 else syn.get(title)
        assert synopsis, "missing synopsis " + title
        m = dict(title=title, year=int(year), genres=lst(genres), cast=lst(cast), synopsis=synopsis, language=lang,
                 rating=None, rating_source=None, review_demo=None, source=SRC_NEW)
    m.update(id=slug(title) + "-" + str(m["year"]), runtime_min=int(rt), runtime_verified=False, runtime_source=RT_NOTE,
             intensity=int(inten), intensity_source="editorial subjective 1-5 scale",
             tags=lst(tags), mood=lst(moods), content_descriptors=descr(desc),
             content_descriptors_source="editorial approximation, unverified; omitted category = none assumed",
             poster=dict(provider=None, url=None))
    movies.append(m)
ids = [m["id"] for m in movies]; assert len(ids) == len(set(ids))
assert len([m for m in movies if m["source"] == SRC_ORIG]) == 32
order = ["id","title","year","genres","cast","synopsis","language","runtime_min","runtime_verified","runtime_source","rating","rating_source","tags","mood","intensity","intensity_source","content_descriptors","content_descriptors_source","review_demo","source","poster"]
json.dump([{k: m[k] for k in order} for m in movies], open(D / "movies.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print("wrote", len(movies), "movies")
