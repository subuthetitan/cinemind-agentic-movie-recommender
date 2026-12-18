"""User data in SQLite: profiles, taste profile, movie states, conversations, agent runs. Parameterised SQL only."""
from __future__ import annotations
import json, sqlite3, threading, time, uuid
from pathlib import Path
from . import config

DEFAULT_PREFS = {"preferred_genres": [], "excluded_genres": [], "languages": [], "runtime_max": None,
                 "exclude_watched": True, "exclude_watchlist": True}
STATES = ("liked", "disliked", "watched", "watchlist")
DEMO_PROFILE = "demo"

SCHEMA = """
CREATE TABLE IF NOT EXISTS profiles(id TEXT PRIMARY KEY, name TEXT NOT NULL, is_demo INTEGER DEFAULT 0, personalization INTEGER DEFAULT 1, prefs TEXT NOT NULL, created REAL);
CREATE TABLE IF NOT EXISTS movie_state(profile_id TEXT, movie_id TEXT, liked INTEGER DEFAULT 0, disliked INTEGER DEFAULT 0, watched INTEGER DEFAULT 0, watchlist INTEGER DEFAULT 0, updated REAL, PRIMARY KEY(profile_id, movie_id));
CREATE TABLE IF NOT EXISTS conversations(id TEXT PRIMARY KEY, profile_id TEXT, state TEXT, created REAL, updated REAL);
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id TEXT, role TEXT, content TEXT, run_id TEXT, created REAL);
CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, conversation_id TEXT, profile_id TEXT, query TEXT, trace TEXT, result TEXT, created REAL);
CREATE TABLE IF NOT EXISTS media_cache(movie_id TEXT PRIMARY KEY, tmdb_id INTEGER, imdb_id TEXT, state TEXT, resolved_at REAL, data TEXT);
CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS journal(id INTEGER PRIMARY KEY AUTOINCREMENT, profile_id TEXT, movie_id TEXT, watched_on TEXT, rating INTEGER, feelings TEXT, note TEXT, reflection TEXT, collections TEXT, created REAL);
CREATE TABLE IF NOT EXISTS onboarding(profile_id TEXT PRIMARY KEY, answers TEXT, updated REAL);
CREATE TABLE IF NOT EXISTS mystery(id TEXT PRIMARY KEY, profile_id TEXT, movie_id TEXT, revealed INTEGER DEFAULT 1, status TEXT DEFAULT 'open', created REAL);
"""

class Store:
    def __init__(self, path: Path = None):
        self.path = str(path or config.DB_PATH)
        self.lock = threading.RLock()
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        with self.lock:
            self.conn.executescript(SCHEMA); self.conn.commit()
        self.ensure_demo()

    def _x(self, sql, args=(), commit=True):
        with self.lock:
            cur = self.conn.execute(sql, args)
            if commit: self.conn.commit()
            return cur

    # profiles
    def ensure_demo(self):
        if not self._x("SELECT 1 FROM profiles WHERE id=?", (DEMO_PROFILE,)).fetchone():
            self._x("INSERT INTO profiles VALUES(?,?,?,?,?,?)", (DEMO_PROFILE, "Demo viewer (synthetic)", 1, 1, json.dumps(DEFAULT_PREFS), time.time()))
    def list_profiles(self):
        return [dict(id=r["id"], name=r["name"], is_demo=bool(r["is_demo"])) for r in self._x("SELECT * FROM profiles ORDER BY created").fetchall()]
    def create_profile(self, name: str):
        pid = "p_" + uuid.uuid4().hex[:8]
        self._x("INSERT INTO profiles VALUES(?,?,?,?,?,?)", (pid, name.strip()[:40], 0, 1, json.dumps(DEFAULT_PREFS), time.time()))
        return pid
    def get_profile(self, pid: str):
        r = self._x("SELECT * FROM profiles WHERE id=?", (pid,)).fetchone()
        if not r: return None
        return dict(id=r["id"], name=r["name"], is_demo=bool(r["is_demo"]), personalization=bool(r["personalization"]),
                    prefs={**DEFAULT_PREFS, **json.loads(r["prefs"])})
    def set_prefs(self, pid, prefs: dict):
        cur = self.get_profile(pid)["prefs"]; cur.update(prefs)
        self._x("UPDATE profiles SET prefs=? WHERE id=?", (json.dumps(cur), pid)); return cur
    def set_personalization(self, pid, on: bool):
        self._x("UPDATE profiles SET personalization=? WHERE id=?", (int(on), pid))
    def reset_personalization(self, pid):
        self._x("DELETE FROM movie_state WHERE profile_id=?", (pid,))
        self._x("DELETE FROM journal WHERE profile_id=?", (pid,)); self._x("DELETE FROM onboarding WHERE profile_id=?", (pid,))
        self._x("UPDATE profiles SET prefs=? WHERE id=?", (json.dumps(DEFAULT_PREFS), pid))

    # movie state
    def set_state(self, pid, mid, state, value=True):
        assert state in STATES
        self._x("INSERT OR IGNORE INTO movie_state(profile_id,movie_id,updated) VALUES(?,?,?)", (pid, mid, time.time()))
        # like and dislike are mutually exclusive
        extra = ""
        if value and state == "liked": extra = ", disliked=0"
        if value and state == "disliked": extra = ", liked=0"
        self._x(f"UPDATE movie_state SET {state}=?{extra}, updated=? WHERE profile_id=? AND movie_id=?", (int(value), time.time(), pid, mid))
    def states(self, pid) -> dict[str, dict]:
        return {r["movie_id"]: {s: bool(r[s]) for s in STATES} for r in self._x("SELECT * FROM movie_state WHERE profile_id=?", (pid,)).fetchall()}
    def ids_with(self, pid, state) -> list[str]:
        assert state in STATES
        return [r["movie_id"] for r in self._x(f"SELECT movie_id FROM movie_state WHERE profile_id=? AND {state}=1 ORDER BY updated", (pid,)).fetchall()]

    # conversations
    def new_conversation(self, pid):
        cid = "c_" + uuid.uuid4().hex[:12]
        self._x("INSERT INTO conversations VALUES(?,?,?,?,?)", (cid, pid, "{}", time.time(), time.time())); return cid
    def get_conversation(self, cid):
        r = self._x("SELECT * FROM conversations WHERE id=?", (cid,)).fetchone()
        return None if not r else dict(id=r["id"], profile_id=r["profile_id"], state=json.loads(r["state"]))
    def save_conv_state(self, cid, state: dict):
        self._x("UPDATE conversations SET state=?, updated=? WHERE id=?", (json.dumps(state), time.time(), cid))
    def add_message(self, cid, role, content, run_id=None):
        self._x("INSERT INTO messages(conversation_id,role,content,run_id,created) VALUES(?,?,?,?,?)", (cid, role, content, run_id, time.time()))
    def messages(self, cid):
        return [dict(role=r["role"], content=r["content"], run_id=r["run_id"]) for r in self._x("SELECT * FROM messages WHERE conversation_id=? ORDER BY id", (cid,)).fetchall()]

    # runs
    def save_run(self, rid, cid, pid, query, trace, result):
        self._x("INSERT INTO runs VALUES(?,?,?,?,?,?,?)", (rid, cid, pid, query, json.dumps(trace), json.dumps(result), time.time()))
    def get_run(self, rid):
        r = self._x("SELECT * FROM runs WHERE id=?", (rid,)).fetchone()
        return None if not r else dict(id=r["id"], conversation_id=r["conversation_id"], query=r["query"], trace=json.loads(r["trace"]), result=json.loads(r["result"]), created=r["created"])
    def list_runs(self, pid, limit=30):
        return [dict(id=r["id"], query=r["query"], created=r["created"], conversation_id=r["conversation_id"])
                for r in self._x("SELECT id,query,created,conversation_id FROM runs WHERE profile_id=? ORDER BY created DESC LIMIT ?", (pid, limit)).fetchall()]

    # media cache / kv
    def media_get(self, mid):
        r = self._x("SELECT * FROM media_cache WHERE movie_id=?", (mid,)).fetchone()
        return None if not r else dict(movie_id=mid, tmdb_id=r["tmdb_id"], imdb_id=r["imdb_id"], state=r["state"], resolved_at=r["resolved_at"], data=json.loads(r["data"]))
    def media_put(self, row):
        self._x("INSERT OR REPLACE INTO media_cache VALUES(?,?,?,?,?,?)", (row["movie_id"], row["tmdb_id"], row["imdb_id"], row["state"], row["resolved_at"], json.dumps(row["data"])))
    def media_stats(self):
        rows = [json.loads(r["data"]) | dict(state=r["state"]) for r in self._x("SELECT state,data FROM media_cache").fetchall()]
        return dict(total=len(rows), resolved=sum(1 for r in rows if r["state"] == "resolved"), poster=sum(1 for r in rows if r.get("poster_path")), trailer=sum(1 for r in rows if r.get("trailer")))
    def kv_get(self, k):
        r = self._x("SELECT v FROM kv WHERE k=?", (k,)).fetchone(); return json.loads(r["v"]) if r else None
    def kv_put(self, k, v): self._x("INSERT OR REPLACE INTO kv VALUES(?,?)", (k, json.dumps(v)))

    # onboarding answers
    def save_onboarding(self, pid, answers: dict): self._x("INSERT OR REPLACE INTO onboarding VALUES(?,?,?)", (pid, json.dumps(answers), time.time()))
    def get_onboarding(self, pid):
        r = self._x("SELECT answers FROM onboarding WHERE profile_id=?", (pid,)).fetchone(); return json.loads(r["answers"]) if r else None

    # journal (also the store for post-watch aftertaste feedback)
    def _jrow(self, r):
        return dict(id=r["id"], movie_id=r["movie_id"], watched_on=r["watched_on"], rating=r["rating"], feelings=json.loads(r["feelings"] or "[]"),
                    note=r["note"] or "", reflection=r["reflection"] or "", collections=json.loads(r["collections"] or "[]"))
    def journal_add(self, pid, mid, watched_on, rating, feelings, note, reflection, collections):
        cur = self._x("INSERT INTO journal(profile_id,movie_id,watched_on,rating,feelings,note,reflection,collections,created) VALUES(?,?,?,?,?,?,?,?,?)",
                      (pid, mid, watched_on, rating, json.dumps(feelings), note, reflection, json.dumps(collections), time.time()))
        self.set_state(pid, mid, "watched", True)
        return cur.lastrowid
    def journal_list(self, pid, mid=None):
        q, a = "SELECT * FROM journal WHERE profile_id=?", [pid]
        if mid: q += " AND movie_id=?"; a.append(mid)
        return [self._jrow(r) for r in self._x(q + " ORDER BY watched_on DESC, id DESC", tuple(a)).fetchall()]
    def journal_delete(self, pid, jid): self._x("DELETE FROM journal WHERE profile_id=? AND id=?", (pid, jid))

    # mystery sessions
    def mystery_new(self, mid_, pid, movie_id): self._x("INSERT INTO mystery(id,profile_id,movie_id,revealed,status,created) VALUES(?,?,?,?,?,?)", (mid_, pid, movie_id, 1, "open", time.time()))
    def mystery_get(self, mid_):
        r = self._x("SELECT * FROM mystery WHERE id=?", (mid_,)).fetchone(); return None if not r else dict(r)
    def mystery_update(self, mid_, revealed=None, status=None):
        if revealed is not None: self._x("UPDATE mystery SET revealed=? WHERE id=?", (revealed, mid_))
        if status: self._x("UPDATE mystery SET status=? WHERE id=?", (status, mid_))

    def reset_demo(self):
        """Clear synthetic demo profile data only; real profiles untouched."""
        self._x("DELETE FROM runs WHERE profile_id=?", (DEMO_PROFILE,))
        self._x("DELETE FROM messages WHERE conversation_id IN (SELECT id FROM conversations WHERE profile_id=?)", (DEMO_PROFILE,))
        self._x("DELETE FROM conversations WHERE profile_id=?", (DEMO_PROFILE,))
        self.reset_personalization(DEMO_PROFILE)
        self._x("UPDATE profiles SET personalization=1 WHERE id=?", (DEMO_PROFILE,))
