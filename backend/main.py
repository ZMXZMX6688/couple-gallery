from contextlib import asynccontextmanager
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles
from backend.config import get_upload_dir
from pydantic import BaseModel, Field, field_validator
from backend.database import (
    delete_photo,
    get_photo,
    init_db,
    insert_comment,
    insert_photo,
    list_comments,
    list_photos,
)
from backend.storage import (
    build_safe_filename,
    delete_file_quietly,
    ensure_upload_dir,
    save_upload_bytes,
)



@asynccontextmanager
async def lifespan(app: FastAPI):
    upload_dir = ensure_upload_dir()
    init_db()
    app.mount("/uploads", StaticFiles(directory=str(upload_dir)), name="uploads")
    yield


app = FastAPI(lifespan=lifespan)


class CommentCreate(BaseModel):
    author: str = Field(..., min_length=1, max_length=50)
    content: str = Field(..., min_length=1, max_length=500)

    @field_validator("author", "content")
    @classmethod
    def strip_and_reject_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Cannot be blank")
        return cleaned


@app.delete("/api/photos/{photo_id}", status_code=204)
def remove_photo(photo_id: int) -> None:
    photo = get_photo(photo_id)
    if not photo:
        raise HTTPException(status_code=404, detail="Photo not found")

    deleted = delete_photo(photo_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Photo not found")

    target = get_upload_dir() / photo["filename"]
    delete_file_quietly(target)


@app.post("/api/photos/{photo_id}/comments", status_code=201)
def create_comment(photo_id: int, payload: CommentCreate) -> dict:
    if not get_photo(photo_id):
        raise HTTPException(status_code=404, detail="Photo not found")

    comment_id = insert_comment(
        photo_id=photo_id,
        author=payload.author,
        content=payload.content,
    )
    return {
        "id": comment_id,
        "photo_id": photo_id,
        "author": payload.author,
        "content": payload.content,
    }


@app.get("/api/photos/{photo_id}/comments")
def get_comments(photo_id: int) -> list[dict]:
    if not get_photo(photo_id):
        raise HTTPException(status_code=404, detail="Photo not found")
    return list_comments(photo_id)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/photos", status_code=201)
async def upload_photo(
    title: str = Form(...),
    file: UploadFile = File(...),
) -> dict:
    try:
        safe_name = build_safe_filename(file.filename or "")
        data = await file.read()
        saved_path = save_upload_bytes(data, safe_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        photo_id = insert_photo(title=title.strip() or "Untitled", filename=safe_name)
    except Exception as exc:
        delete_file_quietly(saved_path)
        raise HTTPException(status_code=500, detail="Failed to save photo record") from exc

    return {
        "id": photo_id,
        "title": title.strip() or "Untitled",
        "filename": safe_name,
        "url": f"/uploads/{safe_name}",
    }


@app.get("/api/photos")
def get_photos() -> list[dict]:
    rows = list_photos()
    return [
        {
            **row,
            "url": f"/uploads/{row['filename']}",
        }
        for row in rows
    ]
