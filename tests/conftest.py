import os, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
for k in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "OLLAMA_MODEL", "LLM_PROVIDER"):
    os.environ.pop(k, None)
os.environ["OFFLINE_MODE"] = "1"
import pytest
from app.services import build_services
for k in ("TMDB_API_KEY", "TMDB_READ_ACCESS_TOKEN", "OMDB_API_KEY"):   # tests must never depend on (or use) a developer's real media keys
    os.environ.pop(k, None)

@pytest.fixture(scope="session")
def svc():
    return build_services(store_path=":memory:", persist=False)

@pytest.fixture()
def profile(svc):
    return svc.store.create_profile("test-" + os.urandom(3).hex())
