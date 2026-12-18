"""LLM provider abstraction (live mode). Keys come from the backend environment only and are never logged or returned.
Providers: gemini, openai, anthropic, ollama. Structured output is validated with Pydantic; failures raise LLMError (never silent)."""
from __future__ import annotations
import hashlib, json, os, re, time
from typing import Optional, Type, TypeVar
import httpx
from pydantic import BaseModel, ValidationError
from . import config

T = TypeVar("T", bound=BaseModel)

class LLMError(Exception): pass

MODELS = {"gemini": os.getenv("GEMINI_MODEL", "gemini-2.5-flash"), "openai": os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
          "anthropic": os.getenv("ANTHROPIC_MODEL", "claude-haiku-4-5"), "ollama": os.getenv("OLLAMA_MODEL", "")}

def detect_provider() -> Optional[str]:
    forced = (os.getenv("LLM_PROVIDER") or "").lower()
    avail = {"gemini": config.env("GEMINI_API_KEY", "GOOGLE_API_KEY"), "openai": config.env("OPENAI_API_KEY"),
             "anthropic": config.env("ANTHROPIC_API_KEY"), "ollama": os.getenv("OLLAMA_MODEL")}
    if os.getenv("OFFLINE_MODE") == "1": return None
    if forced in avail and avail[forced]: return forced
    for p in ("gemini", "openai", "anthropic", "ollama"):
        if avail[p]: return p
    return None

class LLMClient:
    def __init__(self, provider: str, http: httpx.Client | None = None):
        self.provider = provider
        self.model = MODELS[provider]
        self.http = http or httpx.Client(timeout=config.LLM_TIMEOUT)
        self._cache: dict[str, str] = {}
        self.calls = 0

    def _key(self):
        return {"gemini": config.env("GEMINI_API_KEY", "GOOGLE_API_KEY"), "openai": config.env("OPENAI_API_KEY"),
                "anthropic": config.env("ANTHROPIC_API_KEY"), "ollama": None}[self.provider]

    def _raw(self, system: str, user: str) -> str:
        p, key = self.provider, self._key()
        if p == "gemini":
            r = self.http.post(f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent",
                               headers={"x-goog-api-key": key}, json={"systemInstruction": {"parts": [{"text": system}]},
                               "contents": [{"role": "user", "parts": [{"text": user}]}],
                               "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2}})
            self._check(r); return r.json()["candidates"][0]["content"]["parts"][0]["text"]
        if p == "openai":
            r = self.http.post("https://api.openai.com/v1/chat/completions", headers={"Authorization": f"Bearer {key}"},
                               json={"model": self.model, "temperature": 0.2, "response_format": {"type": "json_object"},
                                     "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
            self._check(r); return r.json()["choices"][0]["message"]["content"]
        if p == "anthropic":
            r = self.http.post("https://api.anthropic.com/v1/messages", headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
                               json={"model": self.model, "max_tokens": 1024, "temperature": 0.2, "system": system,
                                     "messages": [{"role": "user", "content": user}]})
            self._check(r); return "".join(b.get("text", "") for b in r.json()["content"])
        if p == "ollama":
            r = self.http.post(os.getenv("OLLAMA_URL", "http://localhost:11434") + "/api/chat",
                               json={"model": self.model, "stream": False, "format": "json",
                                     "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
            self._check(r); return r.json()["message"]["content"]
        raise LLMError("unknown provider")

    @staticmethod
    def _check(r: httpx.Response):
        if r.status_code == 429: raise LLMError("rate limited by provider (HTTP 429)")
        if r.status_code >= 400: raise LLMError(f"provider HTTP {r.status_code}")  # body deliberately not echoed (may contain key hints)

    def complete_json(self, system: str, user: str, schema: Type[T]) -> T:
        ck = hashlib.sha1((self.provider + system + user).encode()).hexdigest()
        text = self._cache.get(ck)
        last: Exception | None = None
        if text is None:
            for attempt in range(config.LLM_RETRIES + 1):
                try:
                    self.calls += 1
                    text = self._raw(system, user + "\nReturn ONLY a JSON object matching the requested schema.")
                    break
                except (httpx.HTTPError, LLMError, KeyError, IndexError) as e:
                    last = e
                    if isinstance(e, LLMError) and "429" in str(e): time.sleep(1.0)
            if text is None: raise LLMError(f"{self.provider} call failed: {type(last).__name__}: {str(last)[:160]}")
        m = re.search(r"\{.*\}", text, re.S)
        try:
            obj = schema.model_validate(json.loads(m.group(0) if m else text))
        except (ValidationError, json.JSONDecodeError) as e:
            raise LLMError(f"model output failed schema validation ({type(e).__name__})")
        if len(self._cache) > 200: self._cache.clear()
        self._cache[ck] = text
        return obj

def get_client(http=None) -> Optional[LLMClient]:
    p = detect_provider()
    return LLMClient(p, http) if p else None
