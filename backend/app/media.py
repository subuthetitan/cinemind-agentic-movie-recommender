"""Media service: posters, official trailers and multi-source ratings from LEGITIMATE, KEY-DRIVEN providers only.

* TMDB (TMDB_API_KEY or TMDB_READ_ACCESS_TOKEN): id resolution by title+year (year verified), posters/backdrops (via /configuration),
  videos (/movie/{id}/videos -> official YouTube trailer), external_ids (IMDb id), TMDB community score (labelled TMDB, never IMDb).
* OMDb (OMDB_API_KEY): IMDb rating and Rotten Tomatoes critics % / Metascore, by IMDb id.
* No scraping, no downloading videos, no fabricated values. Without keys every field is reported as unavailable with a reason.
Results are cached in SQLite (media_cache) with a retrieval timestamp. Keys never leave the server.

Cached snapshot: data/media_snapshot.json is a committed, key-free export of the public TMDB identifiers (poster/backdrop path strings,
YouTube trailer key, imdb id) that were retrieved with a real TMDB key. When NO key is configured the service serves media from it and labels
it "Cached (retrieved <date>) - TMDB" (served_from='snapshot'). A configured key always takes precedence and refreshes from live TMDB.
"""
from __future__ import annotations
import json, os, re, time
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import quote
import httpx
from . import config

TMDB_API = "https://api.themoviedb.org/3"
OMDB_API = "https://www.omdbapi.com/"
POSTER_SIZES = ["w185", "w342", "w500", "w780"]
CACHE_TTL_DAYS = 30
ATTRIBUTION = "This product uses the TMDB API but is not endorsed or certified by TMDB."

SNAPSHOT_PATH = config.DATA_DIR / "media_snapshot.json"
SNAPSHOT_CFG = dict(secure_base_url="https://image.tmdb.org/t/p/", poster_sizes=["w92", "w154", "w185", "w342", "w500", "w780", "original"],
                    backdrop_sizes=["w300", "w780", "w1280", "original"])
_snap_cache: dict = {}

def load_snapshot(path=None) -> dict:
    """Committed key-free media snapshot -> {'meta':..., 'films': {movie_id: {...}}}. Empty when missing/invalid or CINEMIND_NO_SNAPSHOT=1."""
    if os.getenv("CINEMIND_NO_SNAPSHOT") == "1": return dict(meta={}, films={})
    p = path or SNAPSHOT_PATH
    if p not in _snap_cache:
        try:
            j = json.loads(open(p, encoding="utf-8").read())
            _snap_cache[p] = dict(meta=j.get("meta", {}), films=j.get("films", {}))
        except (OSError, ValueError):
            _snap_cache[p] = dict(meta={}, films={})
    return _snap_cache[p]

def _now() -> str: return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def _norm(t: str) -> str:
    import unicodedata
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", t.lower().replace("&", "and")).strip()

def tmdb_token(): return config.env("TMDB_READ_ACCESS_TOKEN")
def tmdb_configured() -> bool: return bool(config.tmdb_key() or tmdb_token())
def omdb_configured() -> bool: return bool(config.omdb_key())

def snapshot_label(retrieved: str | None) -> str:
    return f"Cached (retrieved {(retrieved or 'n/a')[:10]}) - TMDB"

def external_links(m, tmdb_id=None, imdb_id=None) -> dict:
    """Outbound links only (no data scraped). Letterboxd /tmdb/{id} is a real redirect; IMDb needs a verified imdb id."""
    q = quote(f"{m.title} {m.year}")
    return dict(
        letterboxd=dict(url=f"https://letterboxd.com/tmdb/{tmdb_id}" if tmdb_id else f"https://letterboxd.com/search/{quote(m.title)}/", exact=bool(tmdb_id), label="Letterboxd"),
        imdb=dict(url=f"https://www.imdb.com/title/{imdb_id}/" if imdb_id else f"https://www.imdb.com/find/?q={q}&s=tt", exact=bool(imdb_id), label="IMDb"),
        justwatch=dict(url=f"https://www.justwatch.com/in/search?q={quote(m.title)}", exact=False, label="JustWatch (search page; availability not verified here)"),
        tmdb=dict(url=f"https://www.themoviedb.org/movie/{tmdb_id}" if tmdb_id else None, exact=bool(tmdb_id), label="TMDB"),
    )

def pick_trailer(videos: list[dict], lang="en") -> Optional[dict]:
    """Prefer official YouTube 'Trailer' in the requested language; then any YouTube Trailer; then Teaser (flagged). Never fabricates."""
    yt = [v for v in videos if v.get("site") == "YouTube" and v.get("key")]
    def score(v):
        return (v.get("type") == "Trailer", bool(v.get("official")), v.get("iso_639_1") == lang, v.get("size") or 0, v.get("published_at") or "")
    trailers = sorted([v for v in yt if v.get("type") == "Trailer"], key=score, reverse=True)
    pool = trailers or sorted([v for v in yt if v.get("type") == "Teaser"], key=score, reverse=True)
    if not pool: return None
    v = pool[0]
    return dict(key=v["key"], name=v.get("name"), type=v.get("type"), official=bool(v.get("official")), language=v.get("iso_639_1"),
                published_at=v.get("published_at"), site="YouTube",
                embed_url=f"https://www.youtube-nocookie.com/embed/{v['key']}?rel=0&modestbranding=1",
                watch_url=f"https://www.youtube.com/watch?v={v['key']}", source="TMDB /movie/{id}/videos",
                note=None if v.get("type") == "Trailer" else "Only a teaser was listed; no full trailer found")

class MediaService:
    def __init__(self, store, http: httpx.Client | None = None):
        self.store = store
        self.http = http or httpx.Client(timeout=8)

    # ---------------------------------------------------------------- config / status
    def status(self) -> dict:
        snap = load_snapshot(); sm = snap["meta"]; live = tmdb_configured()
        s = self.store.media_stats() if live else dict(total=len(snap["films"]), resolved=len(snap["films"]), poster=sm.get("with_poster", 0), trailer=sm.get("with_trailer", 0))
        mode = "live" if live else "snapshot" if snap["films"] else "none"
        return dict(tmdb_configured=live, omdb_configured=omdb_configured(), cached_films=s["total"], resolved_films=s["resolved"],
                    with_poster=s["poster"], with_trailer=s["trailer"], attribution=ATTRIBUTION,
                    media_mode=mode, media_ready=mode != "none", snapshot_available=bool(snap["films"]), snapshot_films=len(snap["films"]),
                    snapshot_retrieved=sm.get("retrieved_to"), snapshot_label=snapshot_label(sm.get("retrieved_to")) if snap["films"] else None,
                    ratings_note="IMDb rating and Rotten Tomatoes critics % come from OMDb (needs OMDB_API_KEY). Letterboxd has no open public API and Rotten Tomatoes "
                                 "audience score is not offered through a permitted API, so those are shown as 'Rating unavailable' with a link to the platform page.")

    def _tmdb_get(self, path: str, **params) -> dict:
        headers = {}
        if tmdb_token(): headers["Authorization"] = f"Bearer {tmdb_token()}"
        elif config.tmdb_key(): params["api_key"] = config.tmdb_key()
        r = self.http.get(TMDB_API + path, params=params, headers=headers)
        r.raise_for_status()
        return r.json()

    def image_config(self) -> dict:
        cached = self.store.kv_get("tmdb_configuration")
        if cached and time.time() - cached["t"] < 7 * 86400: return cached["v"]
        c = self._tmdb_get("/configuration")["images"]
        v = dict(secure_base_url=c["secure_base_url"], poster_sizes=c.get("poster_sizes", []), backdrop_sizes=c.get("backdrop_sizes", []))
        self.store.kv_put("tmdb_configuration", dict(t=time.time(), v=v)); return v

    def _srcset(self, path: Optional[str], cfg: dict, kind="poster") -> Optional[dict]:
        if not path: return None
        avail = cfg.get("poster_sizes" if kind == "poster" else "backdrop_sizes", [])
        want = POSTER_SIZES if kind == "poster" else ["w780", "w1280"]
        sizes = [s for s in want if s in avail]
        if not sizes: return None
        base = cfg["secure_base_url"].rstrip("/") + "/"
        return dict(src=f"{base}{sizes[min(1, len(sizes) - 1)]}{path}",
                    srcset=", ".join(f"{base}{s}{path} {s[1:]}w" for s in sizes), sizes="(max-width: 640px) 45vw, 240px", provider="TMDB")

    # ---------------------------------------------------------------- committed snapshot (no key needed)
    def snapshot_row(self, m) -> Optional[dict]:
        f = load_snapshot()["films"].get(m.id)
        if not f: return None
        t = f.get("trailer"); retrieved = f.get("retrieved")
        trailer = None if not t else dict(key=t["key"], name=t.get("name"), type=t.get("type") or "Trailer", official=bool(t.get("official")), language=t.get("language"),
                                          published_at=t.get("published_at"), site="YouTube", embed_url=f"https://www.youtube-nocookie.com/embed/{t['key']}?rel=0&modestbranding=1",
                                          watch_url=f"https://www.youtube.com/watch?v={t['key']}", source="TMDB (cached snapshot)",
                                          note=None if t.get("type") in (None, "Trailer") else "Only a teaser was listed; no full trailer found")
        return dict(movie_id=m.id, tmdb_id=f.get("tmdb_id"), imdb_id=f.get("imdb_id"), state="resolved", resolved_at=0,
                    data=dict(reason="matched via committed TMDB snapshot (title+year verified when it was retrieved)", retrieved=retrieved, poster_path=f.get("poster_path"),
                              backdrop_path=f.get("backdrop_path"), tmdb_score=None, trailer=trailer, ratings=[], ratings_note="OMDB_API_KEY not configured", _cfg=SNAPSHOT_CFG))

    # ---------------------------------------------------------------- resolution
    def resolve_tmdb_id(self, m) -> tuple[Optional[int], str]:
        """Search by title+year and VERIFY release year (same title, different year -> must match year). Returns (id, reason)."""
        res = self._tmdb_get("/search/movie", query=m.title, year=m.year, include_adult="false").get("results", [])
        def yr(r): return int((r.get("release_date") or "0000")[:4] or 0)
        ok = [r for r in res if yr(r) == m.year]
        if not ok:   # retry without the year filter, still verifying the year ourselves
            res2 = self._tmdb_get("/search/movie", query=m.title, include_adult="false").get("results", [])
            ok = [r for r in res2 if yr(r) == m.year]
        near = False
        if not ok:   # regional release-year differences: accept +/-1 year ONLY on an exact title match, and say so
            pool_all = {r["id"]: r for r in (res + (res2 if 'res2' in dir() else []))}.values()
            ok = [r for r in pool_all if abs(yr(r) - m.year) == 1 and (_norm(r.get("title", "")) == _norm(m.title) or _norm(r.get("original_title", "")) == _norm(m.title))]
            near = bool(ok)
        if not ok: return None, f"no TMDB result with release year {m.year}"
        exact = [r for r in ok if _norm(r.get("title", "")) == _norm(m.title) or _norm(r.get("original_title", "")) == _norm(m.title)]
        pool = exact or ok
        if not exact and len(pool) > 1: return None, "ambiguous: several different titles in that year, none an exact title match"
        best = max(pool, key=lambda r: r.get("popularity") or 0)
        return best["id"], ("title verified, release year differs by 1 (regional release dates)" if near else "title+year verified") + ("" if exact else " (fuzzy title)")

    def resolve(self, m, force=False) -> dict:
        """Resolve + cache a film. Safe to call without keys: returns state 'not_configured'. Network errors -> state 'error' (not cached as final)."""
        if not tmdb_configured():
            snap = self.snapshot_row(m)
            return self._payload(m, snap, "snapshot") if snap else self._payload(m, None, "not_configured")
        row = self.store.media_get(m.id)
        if row and not force and row["state"] == "resolved" and time.time() - row["resolved_at"] < CACHE_TTL_DAYS * 86400:
            return self._payload(m, row, "cache")
        try:
            tid, why = self.resolve_tmdb_id(m)
            if tid is None:
                row = dict(movie_id=m.id, tmdb_id=None, imdb_id=None, state="unresolved", resolved_at=time.time(), data=dict(reason=why, retrieved=_now()))
                self.store.media_put(row); return self._payload(m, row, "live")
            d = self._tmdb_get(f"/movie/{tid}", append_to_response="videos,external_ids", include_video_language="en,null")
            imdb = (d.get("external_ids") or {}).get("imdb_id") or d.get("imdb_id") or None
            data = dict(reason=why, retrieved=_now(), title=d.get("title"), release_date=d.get("release_date"), poster_path=d.get("poster_path"),
                        backdrop_path=d.get("backdrop_path"), tmdb_score=d.get("vote_average"), tmdb_votes=d.get("vote_count"), overview_available=bool(d.get("overview")),
                        trailer=pick_trailer((d.get("videos") or {}).get("results", [])), ratings=[], ratings_note=None)
            data["_cfg"] = self.image_config()
            if imdb and omdb_configured():
                try: data["ratings"] = self._omdb(imdb)
                except Exception as e: data["ratings_note"] = f"OMDb request failed: {type(e).__name__}"
            elif not omdb_configured(): data["ratings_note"] = "OMDB_API_KEY not configured"
            row = dict(movie_id=m.id, tmdb_id=tid, imdb_id=imdb, state="resolved", resolved_at=time.time(), data=data)
            self.store.media_put(row); return self._payload(m, row, "live")
        except Exception as e:
            snap = self.snapshot_row(m)
            if snap: return self._payload(m, snap, "snapshot", error=f"live refresh failed ({type(e).__name__}); showing the cached snapshot")
            return self._payload(m, None, "error", error=f"{type(e).__name__}: {str(e)[:120]}".replace(config.tmdb_key() or "\0", "***"))

    def _omdb(self, imdb_id: str) -> list[dict]:
        r = self.http.get(OMDB_API, params={"i": imdb_id, "apikey": config.omdb_key()}); r.raise_for_status(); j = r.json()
        if j.get("Response") != "True": raise ValueError(j.get("Error", "OMDb: not found"))
        out = []; now = _now()
        if j.get("imdbRating") not in (None, "N/A"):
            out.append(dict(source="IMDb", value=j["imdbRating"], scale="/10", votes=j.get("imdbVotes"), provider="OMDb", retrieved=now))
        for x in j.get("Ratings", []):
            if x.get("Source") == "Rotten Tomatoes": out.append(dict(source="Rotten Tomatoes (critics)", value=x["Value"].rstrip("%"), scale="%", provider="OMDb", retrieved=now))
        if j.get("Metascore") not in (None, "N/A"):
            out.append(dict(source="Metacritic (Metascore)", value=j["Metascore"], scale="/100", provider="OMDb", retrieved=now))
        return out

    # ---------------------------------------------------------------- response shape
    def _payload(self, m, row, served: str, error: str | None = None) -> dict:
        snapshot = served == "snapshot" and row is not None
        cfgd = tmdb_configured() or snapshot
        tid = row["tmdb_id"] if row else None; imdb = row["imdb_id"] if row else None
        base = dict(movie_id=m.id, tmdb_id=tid, imdb_id=imdb, tmdb_configured=tmdb_configured(), omdb_configured=omdb_configured(), attribution=ATTRIBUTION,
                    links=external_links(m, tid, imdb), poster=None, backdrop=None, trailer=None, ratings=[], rating_placeholders=[], served_from=served,
                    retrieved=None, canonical_id=None, error=error, snapshot=snapshot, source_label=None)
        if not cfgd:
            base.update(state="not_configured", reason="TMDB_API_KEY is not set on the server, so no real poster, trailer or rating can be fetched.")
        elif served == "error":
            base.update(state="error", reason="Provider request failed; nothing was fabricated. " + (error or ""))
        elif row is None:
            base.update(state="unresolved", reason="Not resolved yet (cache only)")
        elif row["state"] != "resolved":
            base.update(state="unresolved", reason=row["data"].get("reason", "unresolved"), retrieved=row["data"].get("retrieved"))
        else:
            d = row["data"]; cfg = d.get("_cfg") or {}
            base.update(state="resolved", reason=d.get("reason"), retrieved=d.get("retrieved"), canonical_id=f"tmdb:{tid}", source_label=snapshot_label(d.get("retrieved")) if snapshot else f"Live - TMDB (retrieved {(d.get('retrieved') or 'n/a')[:10]})" if served == "live" else f"Cached (retrieved {(d.get('retrieved') or 'n/a')[:10]}) - TMDB",
                        poster=self._srcset(d.get("poster_path"), cfg), backdrop=self._srcset(d.get("backdrop_path"), cfg, "backdrop"), trailer=d.get("trailer"))
            rs = list(d.get("ratings", []))
            if d.get("tmdb_score"):
                rs.append(dict(source="TMDB user score", value=f"{d['tmdb_score']:.1f}", scale="/10", votes=d.get("tmdb_votes"), provider="TMDB", retrieved=d.get("retrieved")))
            for r in rs: r["served_from"] = served
            base["ratings"] = rs
            names = {r["source"] for r in rs}
            ph = []
            if "IMDb" not in names: ph.append(dict(source="IMDb", state="unavailable", reason=d.get("ratings_note") or "No IMDb rating returned", url=base["links"]["imdb"]["url"]))
            if "Rotten Tomatoes (critics)" not in names: ph.append(dict(source="Rotten Tomatoes (critics)", state="unavailable", reason=d.get("ratings_note") or "No critics score returned", url=None))
            ph.append(dict(source="Letterboxd", state="unavailable", reason="No open public API - open the Letterboxd page", url=base["links"]["letterboxd"]["url"]))
            ph.append(dict(source="Rotten Tomatoes (audience)", state="unavailable", reason="Audience score is not available through a permitted API", url=None))
            base["rating_placeholders"] = ph
        if base["state"] != "resolved":
            base["rating_placeholders"] = [dict(source=s, state="unavailable", reason=base.get("reason", ""), url=u) for s, u in
                                           (("IMDb", base["links"]["imdb"]["url"]), ("Rotten Tomatoes (critics)", None), ("Letterboxd", base["links"]["letterboxd"]["url"]), ("Rotten Tomatoes (audience)", None))]
        base["audience_vs_critics"] = self.insight(base["ratings"])
        return base

    @staticmethod
    def insight(rs: list[dict]) -> Optional[str]:
        """Only when REAL comparable data exist: IMDb (audience, /10) vs Rotten Tomatoes critics (%)."""
        imdb = next((float(r["value"]) for r in rs if r["source"] == "IMDb"), None)
        rt = next((float(r["value"]) for r in rs if r["source"].startswith("Rotten")), None)
        if imdb is None or rt is None: return None
        diff = rt - imdb * 10
        if abs(diff) < 8: return f"Audiences (IMDb {imdb}/10) and critics (RT {rt:.0f}%) broadly agree."
        return f"Critics (RT {rt:.0f}%) rate it {'higher' if diff > 0 else 'lower'} than IMDb audiences ({imdb}/10) - scales differ, so treat this as a rough signal."

    def get(self, m, resolve=True) -> dict:
        row = self.store.media_get(m.id)
        if row and row["state"] == "resolved" and time.time() - row["resolved_at"] < CACHE_TTL_DAYS * 86400 and tmdb_configured():
            return self._payload(m, row, "cache")
        if not resolve or not tmdb_configured():
            snap = self.snapshot_row(m)       # no key (or cache-only lookup of a not-yet-resolved film): serve the committed snapshot if it has the film
            if snap: return self._payload(m, snap, "snapshot")
            return self._payload(m, row if tmdb_configured() else None, "cache")
        return self.resolve(m)
