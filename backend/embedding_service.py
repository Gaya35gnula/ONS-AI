from __future__ import annotations

import hashlib
import os
from typing import Iterable, List, Optional

from openai import OpenAI

EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
EMBEDDING_DIMENSION = 1536


class EmbeddingService:
    """Generate vector embeddings for knowledge indexing.

    Uses OpenAI when an API key is configured. Falls back to a deterministic
    hash-based embedding for local development so the system can operate
    without remote calls.
    """

    def __init__(self, api_key: Optional[str] = None, model: str = EMBEDDING_MODEL) -> None:
        key = api_key or os.getenv("OPENAI_API_KEY")
        self.model = model
        self._client: Optional[OpenAI] = None
        if key:
            self._client = OpenAI(api_key=key)

    def embed_text(self, text: str) -> List[float]:
        normalized = text.strip()
        if not normalized:
            return [0.0] * EMBEDDING_DIMENSION

        if self._client:
            response = self._client.embeddings.create(model=self.model, input=normalized)
            vector = response.data[0].embedding
            if len(vector) != EMBEDDING_DIMENSION:
                # Some models differ; we pad or truncate to maintain storage schema.
                return self._resize_vector(vector, EMBEDDING_DIMENSION)
            return vector

        # Offline fallback: deterministic hash-based pseudo-embedding
        return self._hash_embedding(normalized)

    @staticmethod
    def _resize_vector(vector: Iterable[float], size: int) -> List[float]:
        values = list(vector)
        if len(values) >= size:
            return values[:size]
        padding = [0.0] * (size - len(values))
        return values + padding

    @staticmethod
    def _hash_embedding(text: str) -> List[float]:
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        # Repeat digest to reach required dimension
        repeats = (EMBEDDING_DIMENSION * 4 + len(digest) - 1) // len(digest)
        buffer = (digest * repeats)[: EMBEDDING_DIMENSION * 4]
        vector = []
        for index in range(0, EMBEDDING_DIMENSION * 4, 4):
            chunk = buffer[index : index + 4]
            value = int.from_bytes(chunk, byteorder="big", signed=False)
            vector.append((value % 1000) / 1000.0)
        return vector