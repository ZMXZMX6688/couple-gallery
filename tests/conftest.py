import pytest
from fastapi.testclient import TestClient

from backend.database import init_db
from backend.main import app
from backend.storage import ensure_upload_dir


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_file = tmp_path / "test_gallery.db"
    upload_dir = tmp_path / "uploads"

    monkeypatch.setenv("COUPLE_GALLERY_DB", str(db_file))
    monkeypatch.setenv("COUPLE_GALLERY_UPLOAD_DIR", str(upload_dir))

    ensure_upload_dir()
    init_db()

    with TestClient(app) as test_client:
        yield test_client
