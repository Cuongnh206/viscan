"""Kiểm thử API end-to-end với TestClient (dữ liệu tạm, không đụng data/ thật)."""
from __future__ import annotations

import io
import os
import tempfile

# Phải đặt biến môi trường TRƯỚC khi import app (config đọc lúc import)
_TMP = tempfile.mkdtemp(prefix="viscan-test-")
os.environ["VISCAN_DATA_DIR"] = _TMP

import cv2  # noqa: E402
import numpy as np  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

from app.main import app  # noqa: E402


def make_scene_jpeg() -> bytes:
    """Ảnh chụp giả lập: tờ giấy trắng có chữ trên nền bàn tối."""
    rng = np.random.default_rng(5)
    desk = np.full((900, 700, 3), (45, 55, 70), np.float32)
    desk += rng.normal(0, 6, desk.shape)
    desk = np.clip(desk, 0, 255).astype(np.uint8)
    page = np.full((620, 460, 3), 242, np.uint8)
    cv2.putText(page, "VI SCAN", (40, 90), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (20, 20, 20), 4, cv2.LINE_AA)
    for i in range(9):
        y = 150 + i * 44
        cv2.line(page, (40, y), (410, y), (40, 40, 40), 4, cv2.LINE_AA)
    src = np.array([[0, 0], [459, 0], [459, 619], [0, 619]], np.float32)
    dst = np.array([[150, 120], [590, 165], [540, 790], [95, 730]], np.float32)
    m = cv2.getPerspectiveTransform(src, dst)
    warped = cv2.warpPerspective(page, m, (700, 900))
    mask = cv2.warpPerspective(np.full((620, 460), 255, np.uint8), m, (700, 900))
    desk[mask > 127] = warped[mask > 127]
    ok, buf = cv2.imencode(".jpg", desk, [cv2.IMWRITE_JPEG_QUALITY, 92])
    assert ok
    return buf.tobytes()


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_index_and_static(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "ViScan" in r.text
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/styles.css").status_code == 200
    assert client.get("/api/health").json()["status"] == "ok"


def test_full_flow(client):
    # 1) tạo tài liệu
    r = client.post("/api/documents", json={})
    assert r.status_code == 201
    doc = r.json()
    doc_id = doc["id"]
    assert doc["page_count"] == 0
    assert doc["title"].startswith("Tài liệu ")

    # 2) upload ảnh → tự phát hiện góc + làm phẳng
    jpeg = make_scene_jpeg()
    r = client.post(f"/api/documents/{doc_id}/pages", files={"file": ("scan.jpg", jpeg, "image/jpeg")})
    assert r.status_code == 201, r.text
    page = r.json()
    page_id = page["id"]
    assert page["filter"] == "magic_color"
    assert len(page["corners"]) == 4
    # 4 góc phát hiện phải gần với vị trí tờ giấy thật (150,120) (590,165) (540,790) (95,730)
    expected = np.array([[150, 120], [590, 165], [540, 790], [95, 730]], np.float32)
    got = np.array(page["corners"], np.float32)
    err = float(np.mean(np.linalg.norm(got - expected, axis=1)))
    assert err < 25.0, f"sai góc {err}px: {got.tolist()}"

    # ảnh gốc & ảnh đã xử lý tải được, đúng định dạng
    r_orig = client.get(page["original_url"])
    assert r_orig.status_code == 200 and r_orig.headers["content-type"] == "image/jpeg"
    r_proc = client.get(page["processed_url"])
    assert r_proc.status_code == 200 and r_proc.headers["content-type"] == "image/jpeg"
    proc_img = np.asarray(Image.open(io.BytesIO(r_proc.content)).convert("RGB"))
    assert proc_img.shape[0] > proc_img.shape[1]  # trang dọc

    # 3) đổi bộ lọc đen trắng
    r = client.post(f"/api/pages/{page_id}/process", json={"filter": "bw"})
    assert r.status_code == 200, r.text
    page = r.json()
    assert page["filter"] == "bw"
    assert ".png?v=" in page["processed_url"]
    r_png = client.get(page["processed_url"])
    assert r_png.status_code == 200 and r_png.headers["content-type"] == "image/png"

    # 4) chỉnh góc thủ công (thu nhỏ 10%)
    corners = page["corners"]
    w, h = page["width"], page["height"]
    inset = [[w * 0.1, h * 0.1], [w * 0.9, h * 0.1], [w * 0.9, h * 0.9], [w * 0.1, h * 0.9]]
    r = client.post(f"/api/pages/{page_id}/process", json={"corners": inset, "filter": "magic_color"})
    assert r.status_code == 200, r.text
    page = r.json()
    assert page["filter"] == "magic_color"
    assert page["corners"][0] == pytest.approx([w * 0.1, h * 0.1], abs=0.5)

    # 5) góc không hợp lệ (lõm: một góc nằm trong tam giác 3 góc kia) → 422
    bad = [[0, 0], [w - 1, 0], [w - 1, h - 1], [w * 0.3, h * 0.2]]
    r = client.post(f"/api/pages/{page_id}/process", json={"corners": bad})
    assert r.status_code == 422
    assert isinstance(r.json()["detail"], str)
    # sai số lượng điểm → 422
    assert client.post(f"/api/pages/{page_id}/process", json={"corners": [[0, 0], [10, 10], [20, 20]]}).status_code == 422
    # bộ lọc lạ → 422
    assert client.post(f"/api/pages/{page_id}/process", json={"filter": "abc"}).status_code == 422
    # trang không tồn tại → 404
    assert client.post("/api/pages/khongtontai/process", json={}).status_code == 404

    # 6) xoay phải rồi xoay trái → kích thước trở lại ban đầu
    r = client.post(f"/api/pages/{page_id}/rotate", json={"direction": "cw"})
    assert r.status_code == 200, r.text
    rot = r.json()
    assert rot["width"] == h and rot["height"] == w
    assert rot["width"] > rot["height"]  # ảnh ngang
    r = client.post(f"/api/pages/{page_id}/rotate", json={"direction": "ccw"})
    assert r.status_code == 200
    rot = r.json()
    assert (rot["width"], rot["height"]) == (w, h)

    # 7) thêm 2 trang nữa (upload nhiều file) rồi kiểm tra thứ tự & di chuyển
    r2 = client.post(f"/api/documents/{doc_id}/pages", files={"file": ("scan2.jpg", jpeg, "image/jpeg")})
    r3 = client.post(f"/api/documents/{doc_id}/pages", files={"file": ("scan3.jpg", jpeg, "image/jpeg")})
    p2, p3 = r2.json(), r3.json()
    assert p2["position"] == 1 and p3["position"] == 2
    r = client.post(f"/api/pages/{p3['id']}/move", json={"direction": "left"})
    assert r.status_code == 200
    ids = [p["id"] for p in r.json()["pages"]]
    assert ids == [page_id, p3["id"], p2["id"]]

    # 8) danh sách tài liệu có thumbnail + số trang
    docs = client.get("/api/documents").json()["documents"]
    mine = next(d for d in docs if d["id"] == doc_id)
    assert mine["page_count"] == 3 and mine["thumbnail_url"]

    # 9) đổi tên
    r = client.patch(f"/api/documents/{doc_id}", json={"title": "Hợp đồng thuê nhà"})
    assert r.status_code == 200 and r.json()["title"] == "Hợp đồng thuê nhà"
    assert client.patch(f"/api/documents/{doc_id}", json={"title": "   "}).status_code == 422

    # 10) xuất PDF: đúng magic bytes, 3 trang, có metadata tiêu đề
    r = client.get(f"/api/documents/{doc_id}/export.pdf")
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    assert r.content[:5] == b"%PDF-"
    import pymupdf

    pdf = pymupdf.open(stream=r.content, filetype="pdf")
    assert pdf.page_count == 3
    assert pdf.metadata["title"] == "Hợp đồng thuê nhà"
    pdf.close()

    # 11) xoá 1 trang rồi xoá tài liệu
    assert client.delete(f"/api/pages/{p3['id']}").status_code == 200
    detail = client.get(f"/api/documents/{doc_id}").json()
    assert [p["id"] for p in detail["pages"]] == [page_id, p2["id"]]
    assert [p["position"] for p in detail["pages"]] == [0, 1]

    assert client.delete(f"/api/documents/{doc_id}").status_code == 200
    assert client.get(f"/api/documents/{doc_id}").status_code == 404
    assert client.delete(f"/api/documents/{doc_id}").status_code == 404


def test_rejects_bad_uploads(client):
    doc_id = client.post("/api/documents", json={"title": "Test lỗi"}).json()["id"]
    # không phải ảnh
    r = client.post(f"/api/documents/{doc_id}/pages", files={"file": ("a.txt", b"hello world", "text/plain")})
    assert r.status_code == 400
    assert "Không đọc được ảnh" in r.json()["detail"]
    # tài liệu không tồn tại
    r = client.post("/api/documents/khongtontai/pages", files={"file": ("a.jpg", make_scene_jpeg(), "image/jpeg")})
    assert r.status_code == 404
    # xuất PDF khi chưa có trang → 409
    r = client.get(f"/api/documents/{doc_id}/export.pdf")
    assert r.status_code == 409
    # media không hợp lệ
    assert client.get("/media/pages/../viscan.db").status_code == 404
    assert client.get("/media/pages/khongco.jpg").status_code == 404
    client.delete(f"/api/documents/{doc_id}")


def test_upload_png_with_alpha_and_exif(client):
    """PNG trong suốt phải được đổ nền trắng; ảnh nhỏ vẫn xử lý được."""
    from PIL import Image as PILImage

    img = PILImage.new("RGBA", (240, 320), (255, 255, 255, 0))
    px = img.load()
    for y in range(40, 280):
        for x in range(40, 200):
            px[x, y] = (30, 30, 30, 255)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    doc_id = client.post("/api/documents", json={}).json()["id"]
    r = client.post(f"/api/documents/{doc_id}/pages", files={"file": ("a.png", buf.getvalue(), "image/png")})
    assert r.status_code == 201, r.text
    page = r.json()
    assert (page["width"], page["height"]) == (240, 320)
    proc = client.get(page["processed_url"])
    arr = np.asarray(PILImage.open(io.BytesIO(proc.content)).convert("RGB"))
    assert arr.mean() > 60  # nền trong suốt đã thành trắng, không bị đen
    client.delete(f"/api/documents/{doc_id}")

def test_large_upload_is_downscaled(monkeypatch):
    """Ảnh quá lớn được thu nhỏ về MAX_STORED_SIDE để tiết kiệm RAM/thời gian khi host yếu."""
    from app import config, services

    img = np.full((900, 1200, 3), 230, np.uint8)  # 1200x900
    ok, buf = cv2.imencode('.jpg', img, [cv2.IMWRITE_JPEG_QUALITY, 85])
    assert ok
    data = buf.tobytes()

    monkeypatch.setattr(config, 'MAX_STORED_SIDE', 600)
    assert services._decode_image(data).shape == (450, 600, 3)

    monkeypatch.setattr(config, 'MAX_STORED_SIDE', 0)  # 0 = giữ nguyên kích thước gốc
    assert services._decode_image(data).shape == (900, 1200, 3)
