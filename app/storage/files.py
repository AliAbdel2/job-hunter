from pathlib import Path
from re import sub

from app.core.config import get_settings


def ensure_storage_layout() -> None:
    settings = get_settings()
    for name in ("jobs", "exports", "raw", "screenshots", "profiles", "drafts", "runs", "companies"):
        Path(settings.data_dir / name).mkdir(parents=True, exist_ok=True)
    Path(settings.chroma_path).mkdir(parents=True, exist_ok=True)


def slugify(value: str) -> str:
    slug = sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "item"


def run_dir(run_id: str) -> Path:
    settings = get_settings()
    path = settings.data_dir / "runs" / slugify(run_id)
    path.mkdir(parents=True, exist_ok=True)
    return path


def company_dir(company_name: str) -> Path:
    settings = get_settings()
    path = settings.data_dir / "companies" / slugify(company_name)
    path.mkdir(parents=True, exist_ok=True)
    return path


def profile_dir(profile_id: str) -> Path:
    settings = get_settings()
    path = settings.data_dir / "profiles" / slugify(profile_id)
    path.mkdir(parents=True, exist_ok=True)
    return path


def drafts_dir() -> Path:
    settings = get_settings()
    path = settings.data_dir / "drafts"
    path.mkdir(parents=True, exist_ok=True)
    return path
