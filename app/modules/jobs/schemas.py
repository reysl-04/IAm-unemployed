from datetime import datetime
from pydantic import BaseModel, ConfigDict

class NormalizedJob(BaseModel):
    source: str
    external_id: str

    title: str
    company: str
    location: str | None = None
    description: str | None = None
    url: str
    salary_min: int | None = None
    salary_max: int | None = None

    source_updated_at: datetime | None = None
    raw_payload: dict

class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source: str
    title: str
    company: str
    location: str | None
    description: str | None
    url: str

    salary_min: int | None
    salary_max: int | None
    last_seen_at: datetime


class JobList(BaseModel):
    jobs: list[JobOut]
    next_cursor: str | None = None