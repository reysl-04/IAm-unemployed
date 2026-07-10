import json

from groq import AsyncGroq

from app.core.config import settings

GROQ_MODEL = "llama-3.3-70b-versatile"
MAX_INPUT_CHARS = 12000

_client = AsyncGroq(api_key=settings.groq_api_key)


class LLMError(Exception):
    pass


_SYSTEM_PROMPT = """You extract a structured profile from a candidate's resume text.
Return ONLY a JSON object with exactly these keys:
- "summary": string, a 1-2 sentence professional summary
- "titles": array of strings, job titles held or clearly targeted
- "skills": array of strings, technical and professional skills
- "years_experience": number, total years of professional experience (0 if unknown)
Base everything strictly on the resume text. Use empty arrays or 0 when unknown."""


async def extract_profile(raw_text: str) -> dict:
    try:
        resp = await _client.chat.completions.create(
            model=GROQ_MODEL,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": raw_text[:MAX_INPUT_CHARS]},
            ],
        )
        content = resp.choices[0].message.content or "{}"
        return json.loads(content)
    except Exception as exc:  # noqa: BLE001
        raise LLMError(f"Groq profile extraction failed: {exc}") from exc
