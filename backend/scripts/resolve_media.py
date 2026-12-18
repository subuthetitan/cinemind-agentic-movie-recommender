r"""Resolve posters / official trailers / ratings for all films and write the audit reports.

Usage:  .venv\Scripts\python backend\scripts\resolve_media.py [--limit N] [--force]
* With TMDB_API_KEY (or TMDB_READ_ACCESS_TOKEN) set in .env: resolves every film via TMDB (title+year verified), caches results in
  backend/.runtime/cinemind.db (media_cache) and OMDb ratings if OMDB_API_KEY is set.
* Without a key: NOTHING is fetched or invented. The audit reports the committed snapshot (data/media_snapshot.json) if present, else 0% resolved.
Outputs: docs/MEDIA_AUDIT.md and docs/TRAILER_COVERAGE_AUDIT.md
"""
import argparse, sys, time
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import config
from app.dataset import MovieDB
from app.media import MediaService, tmdb_configured, omdb_configured
from app.store import Store

DOC = config.ROOT / "docs"

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--limit", type=int, default=0); ap.add_argument("--force", action="store_true"); a = ap.parse_args()
    db = MovieDB(); store = Store(); ms = MediaService(store)
    films = db.movies[: a.limit or None]; rows = []; t0 = time.time()
    print(f"TMDB configured: {tmdb_configured()} | OMDb configured: {omdb_configured()} | films: {len(films)}")
    for m in films:
        p = ms.resolve(m, force=a.force) if tmdb_configured() else ms.get(m, resolve=False)
        tr = p["trailer"]
        rows.append(dict(id=m.id, title=m.title, year=m.year, state=p["state"], canonical=p["canonical_id"] or "-", poster=bool(p["poster"]), trailer=bool(tr),
                         trailer_official=bool(tr and tr["official"]), embed=bool(tr and tr["embed_url"]), fallback=(tr or {}).get("watch_url") or "-",
                         ratings=", ".join(r["source"] for r in p["ratings"]) or "-", reason=(p.get("reason") or "")[:90]))
        if tmdb_configured(): print(f"  {m.id}: {p['state']}")
    n = len(rows); stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    c = lambda k: sum(1 for r in rows if r[k]); res = sum(1 for r in rows if r["state"] == "resolved")
    mode = ("LIVE: keys present, results fetched from TMDB" + (" and OMDb" if omdb_configured() else " (OMDb not configured: no IMDb / Rotten Tomatoes ratings)")) if tmdb_configured() else \
           ("NO KEY: figures come from the committed snapshot data/media_snapshot.json (cached TMDB data); nothing was fetched." if ms.status()["snapshot_available"] else
            "NO KEY: TMDB_API_KEY is not set in this environment, so nothing was resolved. Every figure below is 0 by construction, not a measured failure.")
    head = f"Generated {stamp} by backend/scripts/resolve_media.py\n\n**Mode:** {mode}\n\n"
    (DOC / "MEDIA_AUDIT.md").write_text(
        "# Media audit (posters, canonical ids, ratings)\n\n" + head +
        f"| Metric | Count | % |\n|---|---|---|\n| Films | {n} | 100 |\n| Resolved to a TMDB id (title+year verified) | {res} | {100*res//n}% |\n| Real poster available | {c('poster')} | {100*c('poster')//n}% |\n"
        f"| Ratings from OMDb/TMDB | {sum(1 for r in rows if r['ratings'] != '-')} | {100*sum(1 for r in rows if r['ratings'] != '-')//n}% |\n\n"
        "Films without a real poster are drawn as a clearly labelled stylised fallback card (title/year typography), never presented as the official poster.\n\n"
        "| id | title | year | state | canonical id | poster? | ratings | note |\n|---|---|---|---|---|---|---|---|\n" +
        "\n".join(f"| {r['id']} | {r['title']} | {r['year']} | {r['state']} | {r['canonical']} | {'yes' if r['poster'] else 'no'} | {r['ratings']} | {r['reason']} |" for r in rows) + "\n", encoding="utf-8")
    (DOC / "TRAILER_COVERAGE_AUDIT.md").write_text(
        "# Trailer coverage audit\n\n" + head +
        f"| Metric | Count | % |\n|---|---|---|\n| Films | {n} | 100 |\n| Official YouTube trailer found | {c('trailer_official')} | {100*c('trailer_official')//n}% |\n| Any trailer/teaser found | {c('trailer')} | {100*c('trailer')//n}% |\n"
        f"| Embeddable (youtube-nocookie) | {c('embed')} | {100*c('embed')//n}% |\n\n"
        "'Embed verifiable' means a YouTube key was returned by TMDB; whether a specific video allows embedding is only known by the browser at play time, in which case the UI falls back to the official external watch link. Nothing is downloaded or scraped.\n\n"
        "| id | title | poster? | official trailer? | embed verifiable? | external fallback | source |\n|---|---|---|---|---|---|---|\n" +
        "\n".join(f"| {r['id']} | {r['title']} | {'yes' if r['poster'] else 'no'} | {'yes' if r['trailer_official'] else 'no'} | {'yes' if r['embed'] else 'no'} | {r['fallback']} | {'TMDB /movie/{id}/videos' if r['trailer'] else 'none (' + ('not configured' if not tmdb_configured() else r['state']) + ')'} |" for r in rows) + "\n", encoding="utf-8")
    print(f"resolved {res}/{n}; poster {c('poster')}; trailer {c('trailer')}; audits written to docs/ in {time.time()-t0:.1f}s")

if __name__ == "__main__": main()
