from groq import AsyncGroq
from pydantic import BaseModel, Field, ValidationError, field_validator

from app.core.config import settings

MAX_INPUT_CHARS = 12000

_client = AsyncGroq(api_key=settings.groq_api_key)


class LLMError(Exception):
    pass


class ResumeProfile(BaseModel):
    """The shape we require from the LLM. Anything else is rejected, not stored."""

    summary: str = ""
    titles: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    years_experience: float = Field(default=0, ge=0)

    # LLMs sometimes send `null` instead of an empty list or 0. Treat that as
    # "unknown" rather than failing the whole resume.
    @field_validator("titles", "skills", mode="before")
    @classmethod
    def _none_to_empty_list(cls, value):
        return [] if value is None else value

    @field_validator("years_experience", mode="before")
    @classmethod
    def _none_to_zero(cls, value):
        return 0 if value is None else value


_SYSTEM_PROMPT = """You extract a structured profile from a candidate's resume text.
Return ONLY a JSON object with exactly these keys:
- "summary": string, a 1-2 sentence professional summary
- "titles": array of strings, job titles held or clearly targeted
- "skills": array of strings, technical and professional skills
- "years_experience": number, total years of professional experience (0 if unknown)
Base everything strictly on the resume text. Use empty arrays or 0 when unknown."""


async def _extract_with_model(model: str, raw_text: str) -> ResumeProfile:
    resp = await _client.chat.completions.create(
        model=model,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": raw_text[:MAX_INPUT_CHARS]},
        ],
    )
    content = resp.choices[0].message.content or "{}"
    # Parses the JSON AND checks every field's type in one step.
    return ResumeProfile.model_validate_json(content)


async def extract_profile(raw_text: str) -> dict:
    """Try the primary model; if it errors or returns bad data, try the fallback."""
    models = [settings.groq_model]
    if settings.groq_fallback_model:
        models.append(settings.groq_fallback_model)

    errors: list[str] = []
    for model in models:
        try:
            profile = await _extract_with_model(model, raw_text)
            return profile.model_dump()
        except ValidationError as exc:
            errors.append(f"{model}: invalid output ({exc.error_count()} errors)")
        except Exception as exc:  # noqa: BLE001 - API/network errors: try next model
            errors.append(f"{model}: {exc}")

    raise LLMError("Groq profile extraction failed: " + " | ".join(errors))
