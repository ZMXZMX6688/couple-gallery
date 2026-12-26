from pathlib import Path
import uuid
from backend.config import get_upload_dir

BASE_DIR = Path(__file__).resolve().parent.parent
UPLOAD_DIR = BASE_DIR / "uploads"

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_FILE_BYTES = 10 * 1024 * 1024  # 10 MB


def ensure_upload_dir() -> Path:
    upload_dir = get_upload_dir()
    upload_dir.mkdir(parents=True, exist_ok=True)
    return upload_dir


def build_safe_filename(original_name: str) -> str:
    ext = Path(original_name or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"Unsupported image extension: {ext or 'none'}")
    return f"{uuid.uuid4().hex}{ext}"


def save_upload_bytes(data: bytes, filename: str) -> Path:
    if not data:
        raise ValueError("Empty file")
    if len(data) > MAX_FILE_BYTES:
        raise ValueError("File exceeds size limit")

    ensure_upload_dir()
    target = (UPLOAD_DIR / filename).resolve()
    # 防路径穿越：确保最终落盘路径仍在 UPLOAD_DIR 之内
    if UPLOAD_DIR.resolve() not in target.parents:
        raise ValueError("Invalid target path")

    target.write_bytes(data)
    return target



def delete_file_quietly(target: Path) -> None:
    upload_dir = get_upload_dir().resolve()
    resolved = target.resolve()
    if upload_dir in resolved.parents and resolved.is_file():
        resolved.unlink(missing_ok=True)