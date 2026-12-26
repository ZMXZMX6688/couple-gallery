import io
import sqlite3
import threading
from pathlib import Path

from PIL import Image

from backend.config import get_db_path, get_upload_dir


def _make_jpeg_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (32, 32), color=(120, 180, 240)).save(buf, format="JPEG")
    return buf.getvalue()


def test_photo_comment_delete_lifecycle(client):
    payload = _make_jpeg_bytes()
    res = client.post(
        "/api/photos",
        data={"title": "test-photo"},
        files={"file": ("sample.jpg", payload, "image/jpeg")},
    )
    assert res.status_code == 201
    photo = res.json()
    photo_id = photo["id"]
    stored_file = get_upload_dir() / photo["filename"]
    assert stored_file.exists()

    c_res = client.post(
        f"/api/photos/{photo_id}/comments",
        json={"author": "zmx", "content": "nice shot"},
    )
    assert c_res.status_code == 201

    list_res = client.get(f"/api/photos/{photo_id}/comments")
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1

    del_res = client.delete(f"/api/photos/{photo_id}")
    assert del_res.status_code == 204
    assert not stored_file.exists()


def test_cascade_delete_and_orphan_check(client):
    res = client.post(
        "/api/photos",
        data={"title": "cascade-photo"},
        files={"file": ("cascade.jpg", _make_jpeg_bytes(), "image/jpeg")},
    )
    photo_id = res.json()["id"]

    client.post(
        f"/api/photos/{photo_id}/comments",
        json={"author": "a", "content": "first"},
    )
    client.post(
        f"/api/photos/{photo_id}/comments",
        json={"author": "b", "content": "second"},
    )

    assert client.delete(f"/api/photos/{photo_id}").status_code == 204

    # 用独立 sqlite3 连接核对级联删除是否真的清掉了评论行
    conn = sqlite3.connect(get_db_path())
    try:
        count = conn.execute(
            "SELECT COUNT(*) FROM comments WHERE photo_id = ?", (photo_id,)
        ).fetchone()[0]
    finally:
        conn.close()

    assert count == 0
    assert client.get(f"/api/photos/{photo_id}/comments").status_code == 404


def test_delete_twice_and_validation_errors(client):
    res = client.post(
        "/api/photos",
        data={"title": "idempotent"},
        files={"file": ("idem.jpg", _make_jpeg_bytes(), "image/jpeg")},
    )
    photo_id = res.json()["id"]

    assert client.delete(f"/api/photos/{photo_id}").status_code == 204
    assert client.delete(f"/api/photos/{photo_id}").status_code == 404

    assert (
        client.post(
            f"/api/photos/{photo_id}/comments",
            json={"author": "zmx", "content": "missing photo"},
        ).status_code
        == 404
    )

    bad = client.post(
        f"/api/photos/{photo_id}/comments",
        json={"author": "", "content": ""},
    )
    assert bad.status_code == 422


def test_concurrent_comment_writes_and_delete(client):
    res = client.post(
        "/api/photos",
        data={"title": "concurrent"},
        files={"file": ("conc.jpg", _make_jpeg_bytes(), "image/jpeg")},
    )
    photo_id = res.json()["id"]

    statuses = []
    lock = threading.Lock()

    def worker(i: int):
        r = client.post(
            f"/api/photos/{photo_id}/comments",
            json={"author": f"u{i}", "content": f"msg-{i}"},
        )
        with lock:
            statuses.append(r.status_code)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert all(code in (201, 500, 503) for code in statuses)
    assert statuses.count(201) >= 1

    del_codes = []

    def del_worker():
        r = client.delete(f"/api/photos/{photo_id}")
        with lock:
            del_codes.append(r.status_code)

    t1 = threading.Thread(target=del_worker)
    t2 = threading.Thread(target=del_worker)
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    assert sorted(del_codes) == [204, 404]

def test_blank_comment_rejected_with_422(client):
    # 先上传一张测试图拿到 photo_id（如果已有现成 helper，直接复用即可）
    files = {"file": ("sample.jpg", b"\xff\xd8\xff\xe0test-jpeg", "image/jpeg")}
    upload_res = client.post("/api/photos", data={"title": "test"}, files=files)
    assert upload_res.status_code == 201
    photo_id = upload_res.json()["id"]

    # 纯空白 / 换行 / 制表符应返回 422
    for blank in ["", "   ", "\n\t  "]:
        res = client.post(
            f"/api/photos/{photo_id}/comments",
            json={"author": blank, "content": "valid content"},
        )
        assert res.status_code == 422

        res = client.post(
            f"/api/photos/{photo_id}/comments",
            json={"author": "Alice", "content": blank},
        )
        assert res.status_code == 422

    # 带前后空格的合法评论应被规范化保存
    ok_res = client.post(
        f"/api/photos/{photo_id}/comments",
        json={"author": "  Alice  ", "content": "  nice shot  "},
    )
    assert ok_res.status_code == 201
    body = ok_res.json()
    assert body["author"] == "Alice"
    assert body["content"] == "nice shot"
