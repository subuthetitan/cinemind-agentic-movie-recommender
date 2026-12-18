"""Central configuration. Secrets are read from the environment / backend .env only."""
import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
load_dotenv(ROOT / "backend" / ".env")

DATA_DIR = ROOT / "data"
MOVIES_JSON = DATA_DIR / "movies.json"
RUNTIME_DIR = ROOT / "backend" / ".runtime"          # sqlite db, chroma, poster cache (gitignored)
RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = Path(os.getenv("CINEMIND_DB", RUNTIME_DIR / "cinemind.db"))
CHROMA_DIR = RUNTIME_DIR / "chroma"
POSTER_CACHE = RUNTIME_DIR / "posters"
HF_CACHE = ROOT / ".cache" / "hf"
HF_CACHE.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("HF_HOME", str(HF_CACHE))

EMBEDDING_MODEL = "all-MiniLM-L6-v2"
# FORCE_TFIDF=1 skips the neural model (used by tests / when download is impossible)
FORCE_TFIDF = os.getenv("CINEMIND_FORCE_TFIDF") == "1"
FRONTEND_DIST = ROOT / "frontend" / "dist"

MAX_RETRIEVAL_LOOPS = 2      # query-rewrite loops (bounded)
MIN_RESULTS = 3
TOP_K = 6
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT", "30"))
LLM_RETRIES = 1
RECURSION_LIMIT = 40
CORS_ORIGINS = ["http://localhost:3103", "http://127.0.0.1:3103", "http://localhost:5173", "http://127.0.0.1:8103", "http://localhost:8103"]

def env(*names):
    for n in names:
        v = os.getenv(n)
        if v: return v
    return None

def tmdb_key(): return env("TMDB_API_KEY")
def omdb_key(): return env("OMDB_API_KEY")
