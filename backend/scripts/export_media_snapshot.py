r"""Export the media cache (media_cache table) to the committed, key-free snapshot data/media_snapshot.json.

Usage:  .venv\Scripts\python backend\scripts\export_media_snapshot.py [path\to\cinemind.db]

Only whitelisted, public TMDB identifiers are written per film: tmdb_id, imdb_id, poster/backdrop path strings, the chosen
YouTube trailer (key, name, type, official flag, language, published date) and the retrieval date. No API key, user data,
journal entries or ratings are exported. The source database is opened read-only.
"""
import json, sqlite3, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "media_snapshot.json"

def main():
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "backend" / ".runtime" / "cinemind.db"
    con = sqlite3.connect(f"file:{src.as_posix()}?mode=ro", uri=True)
    films = {}
    for mid, tid, imdb, state, blob in con.execute("SELECT movie_id,tmdb_id,imdb_id,state,data FROM media_cache ORDER BY movie_id"):
        if state != "resolved": continue
        d = json.loads(blob); t = d.get("trailer")
        films[mid] = dict(tmdb_id=tid, imdb_id=imdb, poster_path=d.get("poster_path"), backdrop_path=d.get("backdrop_path"),
                          trailer=None if not t else dict(key=t["key"], name=t.get("name"), type=t.get("type"), official=bool(t.get("official")),
                                                          language=t.get("language"), published_at=t.get("published_at")),
                          retrieved=d.get("retrieved"))
    dates = sorted(f["retrieved"][:10] for f in films.values() if f["retrieved"])
    meta = dict(source="TMDB", note="Cached snapshot of public TMDB identifiers and media paths (no API key). Used only when no TMDB key is configured.",
                attribution="This product uses the TMDB API but is not endorsed or certified by TMDB.",
                retrieved_from=dates[0] if dates else None, retrieved_to=dates[-1] if dates else None, films=len(films),
                with_poster=sum(1 for f in films.values() if f["poster_path"]), with_trailer=sum(1 for f in films.values() if f["trailer"]),
                image_base="https://image.tmdb.org/t/p/")
    OUT.write_text(json.dumps(dict(meta=meta, films=films), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {OUT}: {meta}")

if __name__ == "__main__": main()
