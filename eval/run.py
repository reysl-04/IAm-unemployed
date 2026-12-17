"""Run every eval resume through each system and save the top-k rankings.

Systems (all search the same frozen jobs_eval snapshot):
  vector/<model>  - the production path: Groq profile -> _profile_to_text ->
                    Voyage "query" embedding -> pgvector cosine top-k
  keyword         - Postgres full-text search baseline (keyword_top_k below)

PDF parsing is skipped on purpose: resumes are plain text, so the eval measures
extraction + retrieval, not pypdf.

Every Groq and Voyage result is cached under eval/cache/, keyed by its exact
input, so re-running is free and deterministic. Latency for a cached result is
the latency measured when it was first produced.

Usage (from the repo root):
    uv run python eval/run.py
"""

import asyncio
import hashlib
import json
import time
from datetime import UTC, datetime
from pathlib import Path

from groq import APIStatusError, RateLimitError
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy import text

from common import (
    CACHE_DIR,
    K,
    MODELS,
    OUT_DIR,
    RESULTS_PATH,
    RESUMES_DIR,
    SNAPSHOT_META_PATH,
    eval_database_url,
    slug,
)

from app.core import llm  # noqa: E402
from app.core.embeddings import VOYAGE_MODEL, embed_texts  # noqa: E402
from app.modules.jobs.repository import match_jobs_by_embedding  # noqa: E402
from app.modules.resumes.tasks import _profile_to_text  # noqa: E402

# Which model's profile feeds the keyword baseline (only matters if you use the profile).
KEYWORD_PROFILE_MODEL = MODELS[0]
GROQ_MAX_ATTEMPTS = 5

async def keyword_top_k(
    session: AsyncSession, profile: dict | None, raw_text: str, k: int
) -> list[tuple[int, float]]:

    if profile is None:          # extraction failed -> no results, same as the vector system
        return []

    query_string = f"{" OR ".join(profile["titles"] + profile["skills"])}" 

    stmt = text("""
        SELECT id,
               ts_rank(to_tsvector('english', title || ' ' || coalesce(description, '')),
                       websearch_to_tsquery('english', :query)) AS rank
        FROM jobs
        WHERE is_active
          AND to_tsvector('english', title || ' ' || coalesce(description, ''))
              @@ websearch_to_tsquery('english', :query)
        ORDER BY rank DESC, id
        LIMIT :k
    """)
    rows = (await session.execute(stmt, {"query": query_string, "k": k})).all()
    return [(row.id, row.rank) for row in rows]


# --------------------------------------------------------------------------- #
# Plumbing
# --------------------------------------------------------------------------- #
def _key(*parts: str) -> str:
    return hashlib.sha256("\x00".join(parts).encode()).hexdigest()


def _cache_get(path: Path, key: str) -> dict | None:
    if path.exists():
        data = json.loads(path.read_text())
        if data.get("key") == key:
            return data
    return None


def _cache_put(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n")


async def extract(model: str, resume_name: str, raw_text: str) -> dict:
    """One Groq call with the production prompt and schema, no fallback model.

    Returns {"profile": dict | None, "status": "ok" | "invalid_output" | "api_error", ...}.
    """
    path = CACHE_DIR / "profiles" / slug(model) / f"{resume_name}.json"
    key = _key(model, llm._SYSTEM_PROMPT, raw_text[: llm.MAX_INPUT_CHARS])
    if (cached := _cache_get(path, key)) is not None:
        return cached

    messages = [
        {"role": "system", "content": llm._SYSTEM_PROMPT},
        {"role": "user", "content": raw_text[: llm.MAX_INPUT_CHARS]},
    ]
    result: dict = {"key": key, "model": model, "profile": None, "error": None}
    for attempt in range(1, GROQ_MAX_ATTEMPTS + 1):
        start = time.perf_counter()
        try:
            resp = await llm._client.chat.completions.create(
                model=model, response_format={"type": "json_object"}, messages=messages
            )
        except RateLimitError as exc:
            if attempt == GROQ_MAX_ATTEMPTS:
                raise
            wait = float(exc.response.headers.get("retry-after", 20))
            print(f"    rate limited by Groq, waiting {wait:.0f}s")
            await asyncio.sleep(wait)
            continue
        except APIStatusError as exc:
            # e.g. 400 json_validate_failed: the model didn't produce valid JSON.
            result.update(status="api_error", error=f"{exc.status_code}: {exc.message}"[:500],
                          latency_s=time.perf_counter() - start)
            break
        result["latency_s"] = time.perf_counter() - start
        usage = resp.usage
        result["usage"] = {
            "prompt_tokens": usage.prompt_tokens,
            "completion_tokens": usage.completion_tokens,
            "total_tokens": usage.total_tokens,
        } if usage else None
        content = resp.choices[0].message.content or "{}"
        result["raw_output"] = content
        try:
            result["profile"] = llm.ResumeProfile.model_validate_json(content).model_dump()
            result["status"] = "ok"
        except ValidationError as exc:
            result.update(status="invalid_output", error=str(exc)[:500])
        break

    _cache_put(path, result)
    return result


async def embed_query(text: str) -> list[float]:
    key = _key(VOYAGE_MODEL, "query", text)
    path = CACHE_DIR / "embeddings" / f"{key[:16]}.json"
    if (cached := _cache_get(path, key)) is not None:
        return cached["embedding"]
    embedding = (await embed_texts([text], input_type="query"))[0]
    _cache_put(path, {"key": key, "embedding": embedding})
    return embedding


async def main() -> None:
    resumes = sorted(RESUMES_DIR.glob("*.txt"))
    if not resumes:
        raise SystemExit(f"No resumes in {RESUMES_DIR}")

    engine = create_async_engine(eval_database_url())
    Session = async_sessionmaker(engine, expire_on_commit=False)

    extraction: dict[str, dict[str, dict]] = {slug(m): {} for m in MODELS}
    rankings: dict[str, dict[str, list[dict]]] = {f"vector/{slug(m)}": {} for m in MODELS}
    keyword_enabled = True

    for path in resumes:
        name, raw_text = path.stem, path.read_text()
        print(f"{name}")
        profiles: dict[str, dict | None] = {}

        for model in MODELS:
            ext = await extract(model, name, raw_text)
            extraction[slug(model)][name] = {
                k: ext.get(k) for k in ("status", "error", "latency_s", "usage")
            }
            profiles[model] = ext["profile"]
            system = f"vector/{slug(model)}"
            if ext["profile"] is None:
                print(f"  {system}: extraction {ext['status']} -> no results")
                rankings[system][name] = []
                continue
            embedding = await embed_query(_profile_to_text(ext["profile"], raw_text))
            async with Session() as session:
                hits = await match_jobs_by_embedding(session, embedding, K)
            rankings[system][name] = [
                {"job_id": job.id, "score": round(1 - float(dist), 4)} for job, dist in hits
            ]
            print(f"  {system}: {len(hits)} jobs")

        if keyword_enabled:
            try:
                async with Session() as session:
                    hits = await keyword_top_k(
                        session, profiles[KEYWORD_PROFILE_MODEL], raw_text, K
                    )
                rankings.setdefault("keyword", {})[name] = [
                    {"job_id": int(job_id), "score": round(float(score), 4)}
                    for job_id, score in hits
                ]
                print(f"  keyword: {len(hits)} jobs")
            except NotImplementedError:
                keyword_enabled = False
                print("  keyword: keyword_top_k() not written yet -> skipping keyword system")

    await engine.dispose()

    OUT_DIR.mkdir(exist_ok=True)
    results = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "k": K,
        "models": MODELS,
        "keyword_profile_model": KEYWORD_PROFILE_MODEL,
        "snapshot": json.loads(SNAPSHOT_META_PATH.read_text()),
        "extraction": extraction,
        "rankings": rankings,
    }
    RESULTS_PATH.write_text(json.dumps(results, indent=2) + "\n")
    print(f"\nWrote {RESULTS_PATH.relative_to(RESULTS_PATH.parents[2])}")


if __name__ == "__main__":
    asyncio.run(main())
