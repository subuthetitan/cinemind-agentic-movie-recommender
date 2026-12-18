"""Download/cache the embedding model once (setup step). Failure is not fatal: the app falls back to TF-IDF and says so."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import config  # sets HF_HOME to project .cache
try:
    from app.embeddings import MiniLMEmbedder
    MiniLMEmbedder().encode(["warm up"]); print("Embedding model ready:", config.EMBEDDING_MODEL)
except Exception as e:
    print("WARNING: neural embedding model unavailable (", type(e).__name__, "). The app will use the TF-IDF fallback and show this in Settings.")
