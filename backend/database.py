from pathlib import Path
import sqlite3
from contextlib import contextmanager
from backend.config import get_db_path

# 1. 定位路径：无论从哪里启动服务，库文件都固定落在项目根目录的 gallery.db
BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "gallery.db"


@contextmanager
def get_connection():
    db_path = get_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS photos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                filename TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS comments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                photo_id INTEGER NOT NULL REFERENCES photos(id) ON DELETE CASCADE,
                author TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )


def insert_photo(title: str, filename: str) -> int:
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO photos (title, filename) VALUES (?, ?)",
            (title, filename),
        )
        return int(cur.lastrowid)


def list_photos() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, title, filename, created_at FROM photos ORDER BY id DESC"
        ).fetchall()
        return [dict(r) for r in rows]

def get_photo(photo_id: int) -> dict | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, title, filename, created_at FROM photos WHERE id = ?",
            (photo_id,),
        ).fetchone()
        return dict(row) if row else None


def delete_photo(photo_id: int) -> bool:
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM photos WHERE id = ?", (photo_id,))
        return cur.rowcount > 0


def insert_comment(photo_id: int, author: str, content: str) -> int:
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO comments (photo_id, author, content) VALUES (?, ?, ?)",
            (photo_id, author, content),
        )
        return int(cur.lastrowid)


def list_comments(photo_id: int) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, photo_id, author, content, created_at FROM comments WHERE photo_id = ? ORDER BY id ASC",
            (photo_id,),
        ).fetchall()
        return [dict(r) for r in rows]
