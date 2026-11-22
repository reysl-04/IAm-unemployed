from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path

current_dir = Path(__file__).resolve().parent
app_dir = Path(current_dir).resolve().parent
project_dir = Path(app_dir).resolve().parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=project_dir / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    database_url: str
    
    jwt_access_secret: str
    jwt_refresh_secret: str
    jwt_algorithm: str = "HS256"

    access_token_expire_minutes: int
    refresh_token_expire_days: int

    r2_account_id: str
    r2_access_key_id: str
    r2_secret_access_key: str
    r2_bucket_name: str
    r2_endpoint_url: str

    presigned_url_expiration: int

    redis_url: str
    voyage_api_key: str
    groq_api_key: str
    # Model names live in config so a provider retiring a model is an env-var
    # change (GROQ_MODEL=...), not a code change + redeploy.
    groq_model: str = "openai/gpt-oss-120b"
    groq_fallback_model: str | None = "qwen/qwen3.8-27b"

    ai_dev_jobs_api_key: str

    adzuna_app_id: str
    adzuna_app_key: str
    adzuna_countries: list[str]

    cors_origins: list[str] = ["http://localhost:3000", "http://localhost:5173"]

    resend_api_key: str
    email_from: str = "onboarding@resend.dev"
    frontend_url: str = "http://localhost:5173"

    # Refresh-token cookie. Dev defaults work on localhost; in production the
    # frontend and API are cross-site over HTTPS, so set COOKIE_SECURE=true and
    # COOKIE_SAMESITE=none.
    cookie_secure: bool = False
    cookie_samesite: str = "lax"


settings = Settings() # type: ignore