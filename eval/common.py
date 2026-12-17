"""Shared paths and settings for the matching eval scripts."""

import os
import sys
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
ROOT = EVAL_DIR.parent
RESUMES_DIR = EVAL_DIR / "resumes"
CACHE_DIR = EVAL_DIR / "cache"
OUT_DIR = EVAL_DIR / "out"
RESULTS_PATH = OUT_DIR / "results.json"
LABELS_PATH = EVAL_DIR / "labels.csv"
POOL_KEY_PATH = OUT_DIR / "pool_key.json"
SNAPSHOT_META_PATH = EVAL_DIR / "snapshot_meta.json"

# Make `import app...` work when a script is run as `uv run python eval/<script>.py`.
sys.path.insert(0, str(ROOT))

K = 10

# Hard-coded (not read from settings) so a config change can't silently change
# what an old results.json was measuring.
MODELS = ["openai/gpt-oss-120b", "qwen/qwen3.8-27b"]

EVAL_DB_NAME = "jobs_eval"


def eval_database_url() -> str:
    """EVAL_DATABASE_URL if set, else DATABASE_URL pointed at the jobs_eval database."""
    url = os.environ.get("EVAL_DATABASE_URL")
    if url is None:
        from app.core.config import settings

        base = settings.database_url.split("?", 1)[0]
        url = base.rsplit("/", 1)[0] + "/" + EVAL_DB_NAME
    db_name = url.split("?", 1)[0].rsplit("/", 1)[-1]
    # The snapshot script drops and recreates the jobs table: never let it near a real DB.
    if "eval" not in db_name:
        raise SystemExit(f"Refusing to use database {db_name!r}: its name must contain 'eval'.")
    return url


def slug(model: str) -> str:
    """'openai/gpt-oss-120b' -> 'gpt-oss-120b' (safe for file names and system names)."""
    return model.rsplit("/", 1)[-1]
