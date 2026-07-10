import logging

from app.core import llm, pdf, storage
from app.core.database import AsyncSessionlocal
from app.core.embeddings import embed_texts
from app.modules.matches import services as matches_service
from app.modules.resumes import repository

logger = logging.getLogger(__name__)


def _profile_to_text(profile: dict, raw_text: str) -> str:
    """Flatten the structured profile into a single string to embed."""
    parts = [
        profile.get("summary", ""),
        " ".join(profile.get("titles") or []),
        " ".join(profile.get("skills") or []),
    ]
    text = "\n".join(p for p in parts if p).strip()
    return text or raw_text[:4000]


async def process_resume(ctx, resume_id: int) -> None:
    """Download the PDF, extract a structured profile, embed it, and persist.

    Runs in the arq worker. Flips ResumeExtraction.status
    pending -> processing -> done/failed so the client can poll.
    """
    async with AsyncSessionlocal() as db:
        await repository.update_extraction_status(db, resume_id, "processing")
        try:
            resume = await repository.get_by_id(db, resume_id)
            if resume is None:
                raise ValueError(f"Resume {resume_id} not found")

            data = storage.download_bytes(resume.storage_key)
            raw_text = pdf.extract_text(data)
            profile = await llm.extract_profile(raw_text)

            profile_text = _profile_to_text(profile, raw_text)
            embedding = (await embed_texts([profile_text], input_type="query"))[0]

            # Store the match snapshot BEFORE marking done, so a client that sees
            # status="done" and reads /matches never hits an empty snapshot.
            await matches_service.generate_matches(db, resume_id, embedding)

            await repository.save_extraction_result(
                db, resume_id, raw_text, profile, embedding
            )
        except Exception:
            logger.exception("process_resume failed for resume_id=%s", resume_id)
            await repository.update_extraction_status(db, resume_id, "failed")
            raise
