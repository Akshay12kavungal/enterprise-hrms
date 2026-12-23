import hashlib
import logging
import math
import re
from typing import Iterator
from django.conf import settings

logger = logging.getLogger(__name__)


def _local_deterministic_embedding(text: str, dim: int) -> list[float]:
    """
    Deterministic normalized bag-of-tokens hash embedding used strictly when
    no external LLM/embedding API key is configured (local dev / CI tests).
    """
    vec = [0.0] * max(dim, 32)
    tokens = re.findall(r"[a-z0-9]+", (text or "").lower())
    if not tokens:
        return vec
    for tok in tokens:
        digest = hashlib.sha256(tok.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:4], "big") % len(vec)
        sign = 1.0 if digest[4] % 2 == 0 else -1.0
        vec[idx] += sign
        # Also include bigrams softly via secondary hash
        idx2 = int.from_bytes(digest[5:9], "big") % len(vec)
        vec[idx2] += sign * 0.5
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [round(v / norm, 6) for v in vec]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


class AIClient:
    """
    Configurable OpenAI-compatible LLM and Embedding client.
    Supports OpenAI, Azure OpenAI, Gemini OpenAI-compat, and local Ollama
    via AI_API_KEY, AI_LLM_BASE_URL, AI_LLM_MODEL, and AI_EMBEDDING_MODEL.
    """

    def __init__(self):
        self.api_key = getattr(settings, "AI_API_KEY", "") or ""
        self.base_url = getattr(settings, "AI_LLM_BASE_URL", "") or None
        self.model = getattr(settings, "AI_LLM_MODEL", "gpt-4o-mini")
        self.embedding_model = getattr(settings, "AI_EMBEDDING_MODEL", "text-embedding-3-small")
        self.embedding_dim = int(getattr(settings, "AI_EMBEDDING_DIM", 1536))
        self.mock_fallback = bool(getattr(settings, "AI_MOCK_FALLBACK", True))
        self._client = None

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    def _get_openai_client(self):
        if self._client is None:
            from openai import OpenAI

            kwargs = {"api_key": self.api_key}
            if self.base_url:
                kwargs["base_url"] = self.base_url
            self._client = OpenAI(**kwargs)
        return self._client

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if not self.is_configured:
            if not self.mock_fallback:
                raise RuntimeError("AI_API_KEY is not configured for embeddings.")
            return [_local_deterministic_embedding(t, self.embedding_dim) for t in texts]

        try:
            client = self._get_openai_client()
            resp = client.embeddings.create(model=self.embedding_model, input=texts)
            return [item.embedding for item in resp.data]
        except Exception as exc:
            logger.exception("Embedding API call failed: %s", exc)
            if self.mock_fallback:
                return [_local_deterministic_embedding(t, self.embedding_dim) for t in texts]
            raise

    def embed_query(self, query: str) -> list[float]:
        return self.embed_texts([query])[0]

    def chat_completion(
        self,
        *,
        messages: list[dict],
        tools: list[dict] | None = None,
        temperature: float = 0.2,
        max_tokens: int = 1200,
    ) -> dict:
        """
        Execute a non-streaming chat completion. Returns normalized dict:
        {"content": str, "tool_calls": list[dict], "usage": dict, "mode": "live"|"mock"}
        """
        if not self.is_configured:
            raise RuntimeError("AI_API_KEY not configured")

        client = self._get_openai_client()
        kwargs = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"

        resp = client.chat.completions.create(**kwargs)
        choice = resp.choices[0].message
        tool_calls = []
        if choice.tool_calls:
            for tc in choice.tool_calls:
                tool_calls.append({
                    "id": tc.id,
                    "name": tc.function.name,
                    "arguments": tc.function.arguments,
                })
        usage = {}
        if getattr(resp, "usage", None):
            usage = {
                "prompt_tokens": resp.usage.prompt_tokens,
                "completion_tokens": resp.usage.completion_tokens,
                "total_tokens": resp.usage.total_tokens,
            }
        return {
            "content": choice.content or "",
            "tool_calls": tool_calls,
            "usage": usage,
            "mode": "live",
        }

    def stream_text(self, text: str, chunk_size: int = 24) -> Iterator[str]:
        """Yield text chunks for SSE streaming when synthesizing fallback/grounded answers."""
        words = text.split(" ")
        buf = []
        for w in words:
            buf.append(w)
            if len(" ".join(buf)) >= chunk_size:
                yield " ".join(buf) + " "
                buf = []
        if buf:
            yield " ".join(buf)


_CLIENT_CACHE: dict[tuple, AIClient] = {}


def get_ai_client() -> AIClient:
    """Return a cached AIClient instance keyed by active AI settings."""
    key = (
        getattr(settings, "AI_API_KEY", "") or "",
        getattr(settings, "AI_LLM_BASE_URL", "") or "",
        getattr(settings, "AI_LLM_MODEL", "gpt-4o-mini"),
        getattr(settings, "AI_EMBEDDING_MODEL", "text-embedding-3-small"),
        int(getattr(settings, "AI_EMBEDDING_DIM", 1536)),
        bool(getattr(settings, "AI_MOCK_FALLBACK", True)),
    )
    client = _CLIENT_CACHE.get(key)
    if client is None:
        client = AIClient()
        _CLIENT_CACHE[key] = client
    return client
