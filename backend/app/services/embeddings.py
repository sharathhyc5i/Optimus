"""Embedding providers. Every provider returns unit-length vectors of ``embedding_dimensions``.

- ``hashing`` (default): deterministic, offline, no model download. It captures shared words,
  word pairs and character trigrams, so it finds memories that reuse the same vocabulary. It
  does not understand paraphrase. Use it when no model host is reachable.
- ``ollama``: a local embedding model served by Ollama (for example nomic-embed-text).
  Semantic, and the recommended production choice when Ollama is available.
"""

from __future__ import annotations

import hashlib
import math
import re
from itertools import pairwise
from typing import Protocol

import httpx
from app.core.config import Settings

_TOKEN = re.compile(r"[a-z0-9]+")


class EmbeddingError(RuntimeError):
    pass


class Embedder(Protocol):
    @property
    def dimensions(self) -> int: ...

    async def embed(self, texts: list[str]) -> list[list[float]]: ...


def _normalise(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vector))
    if norm == 0:
        # Empty text: a fixed unit vector keeps cosine distance defined.
        return [1.0] + [0.0] * (len(vector) - 1)
    return [v / norm for v in vector]


class HashingEmbedder:
    def __init__(self, dimensions: int = 384) -> None:
        self._dimensions = dimensions

    @property
    def dimensions(self) -> int:
        return self._dimensions

    async def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(text) for text in texts]

    def _embed_one(self, text: str) -> list[float]:
        tokens = _TOKEN.findall(text.lower())
        features: list[tuple[str, float]] = [(t, 1.0) for t in tokens]
        features += [(f"{a} {b}", 0.7) for a, b in pairwise(tokens)]
        for token in tokens:
            padded = f"#{token}#"
            features += [(padded[i : i + 3], 0.3) for i in range(len(padded) - 2)]
        vector = [0.0] * self._dimensions
        for feature, weight in features:
            digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
            index = int.from_bytes(digest[:4], "little") % self._dimensions
            sign = 1.0 if digest[4] & 1 else -1.0
            vector[index] += sign * weight
        return _normalise(vector)


class OllamaEmbedder:
    def __init__(
        self, base_url: str, model: str, dimensions: int, client: httpx.AsyncClient | None = None
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._dimensions = dimensions
        self._client = client or httpx.AsyncClient(timeout=20.0)

    @property
    def dimensions(self) -> int:
        return self._dimensions

    async def embed(self, texts: list[str]) -> list[list[float]]:
        response = await self._client.post(
            f"{self._base_url}/api/embed", json={"model": self._model, "input": texts}
        )
        if response.status_code != 200:
            raise EmbeddingError(f"embedding service returned {response.status_code}")
        vectors = response.json().get("embeddings")
        if not isinstance(vectors, list) or len(vectors) != len(texts):
            raise EmbeddingError("embedding service returned an unexpected payload")
        result: list[list[float]] = []
        for vector in vectors:
            if len(vector) != self._dimensions:
                raise EmbeddingError(
                    f"model returned {len(vector)} dimensions, expected {self._dimensions}"
                )
            result.append(_normalise([float(v) for v in vector]))
        return result


def build_embedder(settings: Settings) -> Embedder:
    if settings.embedding_provider == "ollama":
        return OllamaEmbedder(
            settings.ollama_base_url, settings.embedding_model, settings.embedding_dimensions
        )
    return HashingEmbedder(settings.embedding_dimensions)
