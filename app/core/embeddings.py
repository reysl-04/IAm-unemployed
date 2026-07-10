from typing import Literal, cast

from voyageai.client_async import AsyncClient

from app.core.config import settings

VOYAGE_MODEL = "voyage-4"
MAX_BATCH_SIZE = 100

_client = AsyncClient(api_key=settings.voyage_api_key, max_retries=5)

class EmbeddingError(Exception):
    pass

async def embed_texts(
        texts: list[str],
        input_type: Literal["document", "query"],
) -> list[list[float]]:
    if not texts:
        return []

    all_embeddings: list[list[float]] = []
    for i in range(0, len(texts), MAX_BATCH_SIZE):
        batch = texts[i: i + MAX_BATCH_SIZE]
        result = await _client.embed(batch, model=VOYAGE_MODEL, input_type=input_type, output_dtype="float")
        all_embeddings.extend(cast(list[list[float]], result.embeddings))
    return all_embeddings