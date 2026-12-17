"""Build the blind labeling sheet from results.json.

For each resume, takes the union of every system's top-k (the "pool"), shuffles
it, and writes eval/labels.csv with an empty `relevant` column. Which system
found each job goes to eval/out/pool_key.json -- don't open it while labeling.

Re-running is safe: labels you already entered are kept, and only jobs that are
new to the pool (e.g. after adding the keyword system) get a blank row.

Usage (from the repo root):
    uv run python eval/pool.py
"""

import asyncio
import csv
import html
import json
import random
import re

from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine

from common import LABELS_PATH, POOL_KEY_PATH, RESULTS_PATH, eval_database_url

from app.modules.jobs.models import Job  # noqa: E402

SEED = 42
SNIPPET_CHARS = 700
FIELDS = ["resume", "job_id", "title", "company", "location", "description", "relevant"]


def _clean(text: str | None) -> str:
    text = re.sub(r"<[^>]+>", " ", html.unescape(text or ""))
    return re.sub(r"\s+", " ", text).strip()


def load_existing_labels() -> dict[tuple[str, int], str]:
    if not LABELS_PATH.exists():
        return {}
    with LABELS_PATH.open(newline="") as f:
        return {(r["resume"], int(r["job_id"])): r["relevant"].strip() for r in csv.DictReader(f)}


async def main() -> None:
    results = json.loads(RESULTS_PATH.read_text())
    existing = load_existing_labels()

    pool_key: dict[str, dict[int, list[str]]] = {}
    for system, by_resume in results["rankings"].items():
        for resume, ranked in by_resume.items():
            for hit in ranked:
                pool_key.setdefault(resume, {}).setdefault(hit["job_id"], []).append(system)

    job_ids = {job_id for jobs in pool_key.values() for job_id in jobs}
    engine = create_async_engine(eval_database_url())
    async with engine.connect() as conn:
        rows = (await conn.execute(
            select(Job.id, Job.title, Job.company, Job.location, Job.description)
            .where(Job.id.in_(job_ids))
        )).all()
    await engine.dispose()
    jobs = {r.id: r for r in rows}

    out_rows, new_rows = [], 0
    for resume in sorted(pool_key):
        ids = sorted(pool_key[resume])
        random.Random(f"{SEED}:{resume}").shuffle(ids)
        for job_id in ids:
            job = jobs[job_id]
            label = existing.get((resume, job_id), "")
            new_rows += (resume, job_id) not in existing
            out_rows.append({
                "resume": resume,
                "job_id": job_id,
                "title": job.title,
                "company": job.company,
                "location": job.location or "",
                "description": _clean(job.description)[:SNIPPET_CHARS],
                "relevant": label,
            })

    with LABELS_PATH.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(out_rows)

    POOL_KEY_PATH.write_text(json.dumps(
        {r: {str(j): s for j, s in jobs_.items()} for r, jobs_ in pool_key.items()}, indent=2
    ) + "\n")

    unlabeled = sum(1 for r in out_rows if r["relevant"] == "")
    print(f"{len(out_rows)} pooled (resume, job) pairs, {new_rows} new, {unlabeled} still unlabeled")
    print(f"Label in {LABELS_PATH.name}: relevant = 1 or 0. Don't open {POOL_KEY_PATH.name}.")


if __name__ == "__main__":
    asyncio.run(main())
