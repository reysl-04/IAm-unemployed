import base64
import json
from abc import ABC, abstractmethod
from datetime import datetime

import httpx
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from . import repository
from .models import Job
from .schemas import JobList, JobOut, NormalizedJob


def _encode_cursor(job: Job) -> str:
    """Opaque token for the last row on a page: (last_seen_at, id)."""
    raw = json.dumps([job.last_seen_at.isoformat(), job.id])
    return base64.urlsafe_b64encode(raw.encode()).decode()


def _decode_cursor(token: str) -> tuple[datetime, int]:
    try:
        raw = base64.urlsafe_b64decode(token.encode()).decode()
        ts_str, job_id = json.loads(raw)
        return datetime.fromisoformat(ts_str), int(job_id)
    except (ValueError, TypeError, json.JSONDecodeError):
        raise HTTPException(status_code=400, detail="Invalid cursor")


async def list_jobs(
    session: AsyncSession, *, limit: int, cursor: str | None = None
) -> JobList:
    decoded = _decode_cursor(cursor) if cursor else None
    rows = await repository.list_active_jobs(session, limit=limit, cursor=decoded)

    # Encode the cursor from the raw ORM row (needs last_seen_at + id) before
    # converting. A full page means there may be more; a short page is the end.
    next_cursor = _encode_cursor(rows[-1]) if len(rows) == limit else None
    return JobList(
        jobs=[JobOut.model_validate(row) for row in rows],
        next_cursor=next_cursor,
    )


async def get_job(session: AsyncSession, job_id: int) -> JobOut:
    job = await repository.get_active_job(session, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return JobOut.model_validate(job)


class JobSourceAdapter(ABC):
    source_name: str

    @abstractmethod
    async def fetch(self) -> list[NormalizedJob]:
        """Fetch and normalize every currently-listed job from this source."""
        ...


class RemoteOKAdapter(JobSourceAdapter):
    source_name = "remoteok"
    API_URL = "https://remoteok.com/api"

    USER_AGENT = "iam-unemployed (contact: reyesalex1004@gmail.com)"

    async def fetch(self) -> list[NormalizedJob]:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(
                self.API_URL, headers={"User-Agent": self.USER_AGENT}
            )
            resp.raise_for_status()
            raw_items = resp.json()

        return [self._normalize(item) for item in raw_items if self._is_valid(item)]

    def _is_valid(self, item: dict) -> bool:
        return bool("id" in item and item.get("position") and item.get("company"))

    def _normalize(self, item: dict) -> NormalizedJob:
        return NormalizedJob(
            source=self.source_name,
            external_id=str(item["id"]),
            title=item["position"],
            company=item["company"],
            location=item.get("location") or None,
            description=item.get("description"),
            url=item.get("url") or item.get("apply_url", ""),

            salary_min=item.get("salary_min") or None,
            salary_max=item.get("salary_max") or None,
            source_updated_at=None,
            raw_payload=item,
        )


class AIDevJobsAdapter(JobSourceAdapter):
    source_name = "ai_dev_jobs"
    BASE_URL = "https://aidevboard.com/api/v1/jobs"

    def __init__(self, api_key: str | None = None, max_pages: int = 20):
        self.api_key = api_key
        self.max_pages = max_pages

    async def fetch(self) -> list[NormalizedJob]:
        jobs: list[NormalizedJob] = []
        headers = {"X-API-Key": self.api_key} if self.api_key else {}
        async with httpx.AsyncClient(timeout=30.0) as client:
            for page in range(1, self.max_pages + 1):
                resp = await client.get(
                    self.BASE_URL,
                    params={"page": page, "limit": 50},
                    headers=headers,
                )
                resp.raise_for_status()
                data = resp.json()
                jobs.extend(self._normalize(item) for item in data.get("jobs", []))
                if not data.get("has_next"):
                    break
        return jobs

    def _normalize(self, item: dict) -> NormalizedJob:
        updated_raw = item.get("updated_at")
        source_updated_at = (
            datetime.fromisoformat(updated_raw) if updated_raw else None
        )
        return NormalizedJob(
            source=self.source_name,
            external_id=item["id"],
            title=item.get("title", ""),
            company=item.get("company_name", ""),
            location=item.get("location"),
            description=item.get("description"),
            url=item.get("apply_url", ""),
            
            salary_min=item.get("salary_min"),
            salary_max=item.get("salary_max"),
            source_updated_at=source_updated_at,
            raw_payload=item,
        )


class AdzunaAdapter(JobSourceAdapter):
    source_name = "adzuna"
    BASE_URL = "https://api.adzuna.com/v1/api/jobs"

    def __init__(
        self,
        app_id: str,
        app_key: str,
        countries: list[str],
        category: str | None = "it-jobs",
        results_per_page: int = 50,
        max_pages_per_country: int = 20,
    ):
        self.app_id = app_id
        self.app_key = app_key
        self.countries = countries

        self.category = category
        self.results_per_page = results_per_page

        self.max_pages_per_country = max_pages_per_country

    async def fetch(self) -> list[NormalizedJob]:
        jobs: list[NormalizedJob] = []
        async with httpx.AsyncClient(timeout=30.0) as client:
            for country in self.countries:
                jobs.extend(await self._fetch_country(client, country))
        return jobs

    async def _fetch_country(
        self, client: httpx.AsyncClient, country: str
    ) -> list[NormalizedJob]:
        country_jobs: list[NormalizedJob] = []
        for page in range(1, self.max_pages_per_country + 1):
            resp = await client.get(
                f"{self.BASE_URL}/{country}/search/{page}",
                params={
                    "app_id": self.app_id,
                    "app_key": self.app_key,
                    "results_per_page": self.results_per_page,
                    "content-type": "application/json",
                },
            )
            resp.raise_for_status()
            results = resp.json().get("results", [])
            if not results:
                break 

            country_jobs.extend(self._normalize(item) for item in results)

            if len(results) < self.results_per_page:
                break  

        return country_jobs

    def _normalize(self, item: dict) -> NormalizedJob:
        company = (item.get("company") or {}).get("display_name", "")
        location = (item.get("location") or {}).get("display_name")
        created_raw = item.get("created")
        source_updated_at = (
            datetime.fromisoformat(created_raw) if created_raw else None
        )
        return NormalizedJob(
            source=self.source_name,
            external_id=str(item["id"]),
            title=item.get("title", ""),
            company=company,
            location=location,
            description=item.get("description"), 
            url=item.get("redirect_url", ""),
            salary_min=int(item["salary_min"]) if item.get("salary_min") else None,
            salary_max=int(item["salary_max"]) if item.get("salary_max") else None,

            source_updated_at=source_updated_at,
            raw_payload=item,
        )