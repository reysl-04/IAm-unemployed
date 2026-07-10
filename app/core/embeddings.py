import asyncio
from typing import Literal, cast

from voyageai.client_async import AsyncClient
from voyageai.error import (
    APIConnectionError,
    RateLimitError,
    ServerError,
    ServiceUnavailableError,
)

from app.core.config import settings

VOYAGE_MODEL = "voyage-4"
MAX_BATCH_SIZE = 15       # keep one request under the free-tier 10K TPM
BASE_BACKOFF = 30.0       # free tier resets per minute
MAX_RETRIES = 6

# Transient failures worth waiting out and retrying. Permanent errors
# (AuthenticationError, InvalidRequestError, ...) are intentionally NOT here —
# retrying a bad key or malformed request just wastes time.
_RETRYABLE_ERRORS = (
    RateLimitError,
    APIConnectionError,
    ServiceUnavailableError,
    ServerError,
)

_client = AsyncClient(api_key=settings.voyage_api_key, max_retries=5)


class EmbeddingError(Exception):
    pass


async def _embed_with_retry(
    batch: list[str],
    input_type: Literal["document", "query"],
) -> list[list[float]]:
    backoff = BASE_BACKOFF
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            result = await _client.embed(
                batch, model=VOYAGE_MODEL, input_type=input_type, output_dtype="float"
            )
            return cast(list[list[float]], result.embeddings)
        except _RETRYABLE_ERRORS as exc:
            if attempt == MAX_RETRIES:
                raise EmbeddingError(
                    f"Voyage embedding failed after {MAX_RETRIES} retries: {exc}"
                ) from exc
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 120)   # exponential, capped at 2 min

    # The loop always returns or raises; this satisfies the type checker.
    raise EmbeddingError("Voyage embedding failed")


async def embed_texts(
    texts: list[str],
    input_type: Literal["document", "query"],
) -> list[list[float]]:
    if not texts:
        return []

    all_embeddings: list[list[float]] = []
    for i in range(0, len(texts), MAX_BATCH_SIZE):
        batch = texts[i: i + MAX_BATCH_SIZE]
        all_embeddings.extend(await _embed_with_retry(batch, input_type))
    return all_embeddings
