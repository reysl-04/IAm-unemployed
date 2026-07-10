from pydantic import BaseModel

from app.modules.jobs.schemas import JobOut


class JobMatch(BaseModel):
    job: JobOut
    score: float
