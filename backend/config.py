import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "couple_gallery.db"
DEFAULT_UPLOAD_DIR = BASE_DIR / "uploads"


def get_db_path() -> Path:
    raw = os.getenv("COUPLE_GALLERY_DB")
    if raw:
        return Path(raw).expanduser().resolve()
    return DEFAULT_DB_PATH


def get_upload_dir() -> Path:
    raw = os.getenv("COUPLE_GALLERY_UPLOAD_DIR")
    if raw:
        return Path(raw).expanduser().resolve()
    return DEFAULT_UPLOAD_DIR
