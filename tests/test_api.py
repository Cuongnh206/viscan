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


def test_each_visitor_has_own_library(client):
    """Mỗi khách (cookie riêng) chỉ thấy và thao tác được tài liệu của mình."""
    mine = client.post("/api/documents", json={"title": "Của khách A"}).json()
    r = client.post(f"/api/documents/{mine['id']}/pages", files={"file": ("a.jpg", make_scene_jpeg(), "image/jpeg")})
    assert r.status_code == 201, r.text
    page = r.json()

    other = TestClient(app)
    try:
        assert all(d["id"] != mine["id"] for d in other.get("/api/documents").json()["documents"])
        # thao tác trên tài liệu / trang / file của A đều bị coi như không tồn tại
        assert other.get(f"/api/documents/{mine['id']}").status_code == 404
        assert other.patch(f"/api/documents/{mine['id']}", json={"title": "chiếm đoạt"}).status_code == 404
        assert other.delete(f"/api/documents/{mine['id']}").status_code == 404
        assert other.get(f"/api/documents/{mine['id']}/export.pdf").status_code == 404
        r = other.post(
            f"/api/documents/{mine['id']}/pages",
            files={"file": ("b.jpg", make_scene_jpeg(), "image/jpeg")},
        )
        assert r.status_code == 404
        assert other.get(f"/api/pages/{page['id']}").status_code == 404
        assert other.post(f"/api/pages/{page['id']}/process", json={}).status_code == 404
        assert other.post(f"/api/pages/{page['id']}/rotate", json={"direction": "cw"}).status_code == 404
        assert other.post(f"/api/pages/{page['id']}/move", json={"direction": "left"}).status_code == 404
        assert other.delete(f"/api/pages/{page['id']}").status_code == 404
        assert other.get(page["original_url"]).status_code == 404
        assert other.get(page["processed_url"]).status_code == 404

        # B vẫn tạo và dùng thư viện riêng bình thường; A không thấy tài liệu của B
        theirs = other.post("/api/documents", json={"title": "Của khách B"}).json()
        assert theirs["id"] != mine["id"]
        assert [d["id"] for d in other.get("/api/documents").json()["documents"]] == [theirs["id"]]
        a_docs = [d["id"] for d in client.get("/api/documents").json()["documents"]]
        assert mine["id"] in a_docs and theirs["id"] not in a_docs
    finally:
        other.close()

    # A vẫn xem / xoá được tài liệu của mình
    assert client.get(f"/api/documents/{mine['id']}").status_code == 200
    assert client.get(page["processed_url"]).status_code == 200
    assert client.delete(f"/api/documents/{mine['id']}").status_code == 200


def test_legacy_documents_claimed_by_first_visitor(client):
    """Tài liệu từ bản cũ (chưa có chủ) được giao cho khách đầu tiên mở app."""
    from app import repository as repo
    from app.services import now_iso

    repo.create_document("legacy000001", "Tài liệu bản cũ", now_iso(), "")
    assert client.get("/api/documents/legacy000001").status_code == 404  # khách cũ không tự thấy
    newcomer = TestClient(app)
    try:
        docs = newcomer.get("/api/documents").json()["documents"]
        assert any(d["id"] == "legacy000001" for d in docs)
        assert newcomer.get("/api/documents/legacy000001").status_code == 200
        assert newcomer.delete("/api/documents/legacy000001").status_code == 200
    finally:
        newcomer.close()


def test_init_db_migrates_old_schema(tmp_path, monkeypatch):
    """DB tạo từ bản cũ (chưa có cột owner_id) được tự nâng cấp, dữ liệu cũ giữ nguyên."""
    import sqlite3

    from app import config, repository as repo

    db = tmp_path / "old.db"
    conn = sqlite3.connect(db)
    conn.executescript(
        """
        CREATE TABLE documents (id TEXT PRIMARY KEY, title TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
        CREATE TABLE pages (id TEXT PRIMARY KEY, document_id TEXT NOT NULL, position INTEGER NOT NULL,
            original_file TEXT NOT NULL, processed_file TEXT NOT NULL, width INTEGER NOT NULL, height INTEGER NOT NULL,
            corners TEXT NOT NULL, filter TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
        INSERT INTO documents VALUES ('olddoc000001', 'Tài liệu cũ', '2026-01-01T00:00:00+00:00', '2026-01-01T00:00:00+00:00');
        INSERT INTO pages VALUES ('oldpage00001', 'olddoc000001', 0, 'a.jpg', 'b.jpg', 10, 10, '[]', 'magic_color', '2026-01-01T00:00:00+00:00', '2026-01-01T00:00:00+00:00');
        """
    )
    conn.commit()
    conn.close()

    monkeypatch.setattr(config, "DB_PATH", db)
    repo.init_db()
    repo.init_db()  # gọi lại lần nữa vẫn an toàn
    assert repo.get_document("olddoc000001")["owner_id"] == ""
    assert repo.claim_legacy_documents("a" * 32) == 1
    assert repo.get_document("olddoc000001")["owner_id"] == "a" * 32
    assert repo.list_documents("a" * 32)[0]["id"] == "olddoc000001"
    assert repo.list_documents("b" * 32) == []
    assert repo.list_documents("a" * 32)[0]["page_count"] == 1
    # xoá tài liệu trên DB cũ cũng dọn luôn trang (không phụ thuộc FK cascade)
    assert repo.get_page("oldpage00001")["ocr_text"] == ""  # cột OCR mới được thêm với giá trị rỗng
    assert repo.delete_document("olddoc000001", "b" * 32) is False
    assert repo.delete_document("olddoc000001", "a" * 32) is True
    assert repo.get_page("oldpage00001") is None


def _upload(client, doc_id, count=1):
    pages = []
    for i in range(count):
        r = client.post(
            f"/api/documents/{doc_id}/pages",
            files={"file": (f"scan{i}.jpg", make_scene_jpeg(), "image/jpeg")},
        )
        assert r.status_code == 201, r.text
        pages.append(r.json())
    return pages


def test_filters_endpoint_lists_new_filters(client):
    data = client.get("/api/filters").json()
    ids = [f["id"] for f in data["filters"]]
    assert data["default"] == "magic_color"
    assert {"original", "magic_color", "enhance", "lighten", "print", "grayscale", "bw"} <= set(ids)


def test_reorder_process_all_and_search(client):
    """Kéo-thả đổi thứ tự trang, áp bộ lọc cho tất cả trang, tìm kiếm & sắp xếp thư viện."""
    from app import repository as repo

    doc = client.post("/api/documents", json={"title": "Hợp đồng ABC thuê nhà"}).json()
    doc_id = doc["id"]
    p1, p2, p3 = _upload(client, doc_id, 3)

    # đưa trang 3 lên đầu, trang 1 xuống cuối
    r = client.post(f"/api/pages/{p3['id']}/reorder", json={"position": 0})
    assert r.status_code == 200, r.text
    pages = r.json()["pages"]
    assert [p["id"] for p in pages] == [p3["id"], p1["id"], p2["id"]]
    assert [p["position"] for p in pages] == [0, 1, 2]
    r = client.post(f"/api/pages/{p1['id']}/reorder", json={"position": 99})  # vượt quá → kẹp về cuối
    assert r.status_code == 200
    pages = r.json()["pages"]
    assert [p["id"] for p in pages] == [p3["id"], p2["id"], p1["id"]]
    assert [p["position"] for p in pages] == [0, 1, 2]
    assert client.post(f"/api/pages/{p1['id']}/reorder", json={"position": -1}).status_code == 422

    # áp bộ lọc "Làm sáng" cho tất cả trang
    r = client.post(f"/api/documents/{doc_id}/process-all", json={"filter": "lighten"})
    assert r.status_code == 200, r.text
    detail = r.json()
    assert detail["page_count"] == 3
    assert all(p["filter"] == "lighten" for p in detail["pages"])
    assert all(".jpg?v=" in p["processed_url"] for p in detail["pages"])
    assert client.post(f"/api/documents/{doc_id}/process-all", json={"filter": "khong_co"}).status_code == 422

    # tìm theo tiêu đề
    found = client.get("/api/documents", params={"q": "ABC"}).json()["documents"]
    assert [d["id"] for d in found] == [doc_id]
    assert client.get("/api/documents", params={"q": "khong-tim-thay"}).json()["documents"] == []
    # ký tự đại diện của LIKE được thoát đúng (không khớp tất cả)
    assert client.get("/api/documents", params={"q": "%"}).json()["documents"] == []

    # tìm theo văn bản OCR của trang
    repo.update_page(p2["id"], {"ocr_text": "Điều khoản thanh toán tiền cọc", "ocr_json": "{}"})
    found = client.get("/api/documents", params={"q": "tiền cọc"}).json()["documents"]
    assert [d["id"] for d in found] == [doc_id]
    assert found[0]["has_text"] is True

    # sắp xếp theo tên & số trang không lỗi
    assert client.get("/api/documents", params={"sort": "title"}).status_code == 200
    assert client.get("/api/documents", params={"sort": "pages"}).status_code == 200
    assert client.get("/api/documents", params={"sort": "la-lam"}).status_code == 200

    # khách khác không tìm thấy tài liệu này dù biết từ khoá
    other = TestClient(app)
    try:
        assert other.get("/api/documents", params={"q": "tiền cọc"}).json()["documents"] == []
        assert other.get("/api/documents", params={"q": "ABC"}).json()["documents"] == []
        assert other.post(f"/api/pages/{p3['id']}/reorder", json={"position": 0}).status_code == 404
        assert other.post(f"/api/documents/{doc_id}/process-all", json={"filter": "bw"}).status_code == 404
    finally:
        other.close()

    assert client.delete(f"/api/documents/{doc_id}").status_code == 200


def test_ocr_flow_search_and_searchable_pdf(client, monkeypatch):
    """OCR (giả lập Tesseract): lưu văn bản, tìm kiếm, PDF tìm kiếm được, phân quyền theo khách."""
    from app import ocr as ocr_mod

    doc = client.post("/api/documents", json={"title": "Biên bản OCR"}).json()
    doc_id = doc["id"]
    page = _upload(client, doc_id)[0]

    # 1) máy chủ chưa cài Tesseract → API báo 503 kèm thông điệp, app vẫn chạy
    monkeypatch.setattr(ocr_mod, "_probe", lambda: (False, ()))
    st = client.get("/api/ocr/status").json()
    assert st["available"] is False and st["message"]
    r = client.post(f"/api/pages/{page['id']}/ocr")
    assert r.status_code == 503
    assert client.post(f"/api/documents/{doc_id}/ocr").status_code == 503

    # 2) giả lập Tesseract có sẵn
    line_text = "Hợp đồng mua bán nhà đất ViScan"
    calls = {"n": 0}

    def fake_recognize(path):
        calls["n"] += 1
        assert str(path).endswith((".jpg", ".png"))
        return {
            "text": line_text,
            "width": page["width"],
            "height": page["height"],
            "lines": [{"text": line_text, "x": 60, "y": 90, "w": 300, "h": 28, "conf": 92.0}],
        }

    monkeypatch.setattr(ocr_mod, "_probe", lambda: (True, ("eng", "vie")))
    monkeypatch.setattr(ocr_mod, "recognize", fake_recognize)
    st = client.get("/api/ocr/status").json()
    assert st["available"] is True and "vie" in st["active"]

    # chưa OCR → không có văn bản
    before = client.get(f"/api/pages/{page['id']}/text").json()
    assert before["has_text"] is False and before["text"] == ""
    assert page["has_text"] is False

    r = client.post(f"/api/pages/{page['id']}/ocr")
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["recognized"] is True and data["has_text"] is True
    assert data["text"] == line_text
    assert data["page"]["has_text"] is True
    assert calls["n"] == 1

    after = client.get(f"/api/pages/{page['id']}/text").json()
    assert after["has_text"] is True and after["text"] == line_text
    assert len(after["lines"]) == 1 and after["lines"][0]["text"] == line_text

    # tìm trong thư viện theo văn bản OCR
    found = client.get("/api/documents", params={"q": "mua bán"}).json()["documents"]
    assert [d["id"] for d in found] == [doc_id]
    assert found[0]["has_text"] is True

    # OCR lại cả tài liệu: trang đã có chữ được bỏ qua, force=True thì làm lại
    r = client.post(f"/api/documents/{doc_id}/ocr").json()
    assert (r["recognized"], r["skipped"], r["failed"]) == (0, 1, 0)
    r = client.post(f"/api/documents/{doc_id}/ocr", params={"force": "true"}).json()
    assert (r["recognized"], r["skipped"], r["failed"]) == (1, 0, 0)
    assert calls["n"] == 2

    # PDF mặc định có lớp chữ ẩn để tìm kiếm / copy; searchable=0 thì không
    import pymupdf

    r = client.get(f"/api/documents/{doc_id}/export.pdf")
    assert r.status_code == 200 and r.content[:5] == b"%PDF-"
    pdf = pymupdf.open(stream=r.content, filetype="pdf")
    assert pdf.page_count == 1
    assert line_text in pdf[0].get_text()
    pdf.close()
    r = client.get(f"/api/documents/{doc_id}/export.pdf", params={"searchable": "0"})
    pdf = pymupdf.open(stream=r.content, filetype="pdf")
    assert pdf[0].get_text().strip() == ""
    pdf.close()

    # khách khác không OCR / không đọc được văn bản / không tìm thấy / không tải PDF của chủ
    other = TestClient(app)
    try:
        assert other.get(f"/api/pages/{page['id']}/text").status_code == 404
        assert other.post(f"/api/pages/{page['id']}/ocr").status_code == 404
        assert other.post(f"/api/documents/{doc_id}/ocr").status_code == 404
        assert other.get("/api/documents", params={"q": "mua bán"}).json()["documents"] == []
        assert other.get(f"/api/documents/{doc_id}/export.pdf").status_code == 404
    finally:
        other.close()

    assert client.delete(f"/api/documents/{doc_id}").status_code == 200


def test_export_pdf_options(client):
    """Xuất PDF: chất lượng nhỏ gọn, mật khẩu, watermark; kiểm tra quyền sở hữu."""
    import pymupdf

    doc = client.post("/api/documents", json={"title": "Hợp đồng có mật khẩu"}).json()
    doc_id = doc["id"]
    _upload(client, doc_id, 2)
    url = f"/api/documents/{doc_id}/export.pdf"

    high = client.get(url)
    small = client.get(url, params={"quality": "small"})
    assert high.status_code == 200 and small.status_code == 200
    assert len(small.content) < len(high.content)
    assert client.get(url, params={"quality": "ultra"}).status_code == 422
    assert client.get(url, params={"password": "12"}).status_code == 422

    # mật khẩu: mở phải nhập đúng mật khẩu mới xem được
    locked = client.get(url, params={"password": "vis1234"})
    assert locked.status_code == 200
    pdf = pymupdf.open(stream=locked.content, filetype="pdf")
    assert pdf.needs_pass
    assert pdf.authenticate("0000") == 0
    assert pdf.authenticate("vis1234") > 0
    assert pdf.page_count == 2
    pdf.close()

    # watermark: mỗi trang có thêm lớp ảnh watermark
    plain = pymupdf.open(stream=high.content, filetype="pdf")
    imgs_plain = len(plain[0].get_images(full=True))
    plain.close()
    marked = client.get(url, params={"watermark": "BẢN SAO - ViScan"})
    assert marked.status_code == 200 and len(marked.content) > len(high.content)
    pdf = pymupdf.open(stream=marked.content, filetype="pdf")
    assert len(pdf[0].get_images(full=True)) == imgs_plain + 1
    assert pdf.page_count == 2
    pdf.close()

    other = TestClient(app)
    try:
        assert other.get(url).status_code == 404
    finally:
        other.close()
    assert client.delete(f"/api/documents/{doc_id}").status_code == 200


def test_export_zip_long_image_and_cleanup(client):
    """Xuất ảnh ZIP (kèm OCR), ảnh dài JPG, và dọn file xuất khi xoá tài liệu."""
    import zipfile

    from app import config, repository as repo

    doc = client.post("/api/documents", json={"title": "Tài liệu ảnh"}).json()
    doc_id = doc["id"]
    p1, p2 = _upload(client, doc_id, 2)
    repo.update_page(p1["id"], {"ocr_text": "Nội dung trang một", "ocr_json": "{}"})

    r = client.get(f"/api/documents/{doc_id}/export.zip")
    assert r.status_code == 200 and r.headers["content-type"] == "application/zip"
    zf = zipfile.ZipFile(io.BytesIO(r.content))
    names = zf.namelist()
    assert "trang-01.jpg" in names and "trang-02.jpg" in names
    assert "van-ban-ocr.txt" in names
    assert "Nội dung trang một" in zf.read("van-ban-ocr.txt").decode("utf-8")

    r = client.get(f"/api/documents/{doc_id}/export.long.jpg", params={"width": 600})
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
    long_img = np.asarray(Image.open(io.BytesIO(r.content)).convert("RGB"))
    assert long_img.shape[1] == 600
    # 2 trang (mỗi trang gốc ~700x900 → cao ~771 sau khi co về rộng 600) + khe trắng 16px
    assert long_img.shape[0] > 600 * 2
    # khe giữa 2 trang là màu trắng
    gap_row = long_img[long_img.shape[0] // 2]
    assert gap_row.mean() > 240

    other = TestClient(app)
    try:
        assert other.get(f"/api/documents/{doc_id}/export.zip").status_code == 404
        assert other.get(f"/api/documents/{doc_id}/export.long.jpg").status_code == 404
    finally:
        other.close()

    assert client.delete(f"/api/documents/{doc_id}").status_code == 200
    assert list(config.EXPORTS_DIR.glob(f"{doc_id}-*")) == []
    assert list(config.EXPORTS_DIR.glob(f"{doc_id}.pdf")) == []


def _plain_jpeg(width, height):
    """Ảnh 'trang giấy' trắng có các dòng chữ giả, tỉ lệ đúng width×height (không bị cắt góc)."""
    img = np.full((height, width, 3), 255, np.uint8)
    for i in range(8):
        y = int(height * (0.15 + i * 0.09))
        cv2.line(img, (int(width * 0.12), y), (int(width * 0.88), y), (25, 25, 25), max(3, width // 150))
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 90])
    assert ok
    return buf.tobytes()


def test_pdf_paper_size_is_automatic(client):
    """Khổ giấy PDF tự quyết theo tỉ lệ trang: A4 / Letter / khổ theo nội dung, không cần người dùng chỉnh."""
    import pymupdf

    from app.services import detect_paper_size

    w, h, name = detect_paper_size(800, 1131)
    assert name == "A4" and abs(w - 595.28) < 0.1 and abs(h - 841.89) < 0.1
    w, h, name = detect_paper_size(1131, 800)
    assert name == "A4" and w > h and abs(w - 841.89) < 0.1 and abs(h - 595.28) < 0.1
    w, h, name = detect_paper_size(850, 1100)
    assert name == "Letter" and abs(w - 612.0) < 0.1 and abs(h - 792.0) < 0.1
    w, h, name = detect_paper_size(612, 1008)
    assert name == "Legal"
    w, h, name = detect_paper_size(500, 1500)
    assert name == "Tự động" and abs(h - 841.89) < 0.1 and abs(h / w - 3.0) < 0.01
    w, h, name = detect_paper_size(1000, 1000)
    assert name == "Tự động" and abs(w - h) < 0.1  # ảnh vuông → trang vuông

    doc = client.post("/api/documents", json={"title": "Khổ giấy tự động"}).json()
    doc_id = doc["id"]
    sizes = [(800, 1131), (1131, 800), (500, 1500), (850, 1100)]
    for width, height in sizes:
        r = client.post(
            f"/api/documents/{doc_id}/pages",
            files={"file": ("scan.jpg", _plain_jpeg(width, height), "image/jpeg")},
        )
        assert r.status_code == 201, r.text

    r = client.get(f"/api/documents/{doc_id}/export.pdf", params={"quality": "high"})
    assert r.status_code == 200
    pdf = pymupdf.open(stream=r.content, filetype="pdf")
    assert pdf.page_count == 4
    rects = [(round(p.rect.width, 1), round(p.rect.height, 1)) for p in pdf]
    # không có tuỳ chọn khổ giấy trong URL — PDF vẫn tự đúng khổ
    assert all(p.rect.width > 0 and p.rect.height > 0 for p in pdf)
    pdf.close()

    assert abs(rects[0][0] - 595.28) < 0.6 and abs(rects[0][1] - 841.89) < 0.6  # A4 dọc
    assert abs(rects[1][0] - 841.89) < 0.6 and abs(rects[1][1] - 595.28) < 0.6  # A4 ngang
    assert abs(rects[2][1] - 841.89) < 0.6 and abs(rects[2][1] / rects[2][0] - 3.0) < 0.03  # hoá đơn dài
    assert abs(rects[3][0] - 612.0) < 0.6 and abs(rects[3][1] - 792.0) < 0.6  # Letter
    assert client.delete(f"/api/documents/{doc_id}").status_code == 200


def test_id_card_compose(client):
    """Ghép mặt trước + mặt sau CCCD/CMND thành 1 trang A4 nền trắng."""
    doc = client.post("/api/documents", json={"title": "CCCD của tôi"}).json()
    doc_id = doc["id"]
    jpeg = make_scene_jpeg()
    r = client.post(
        f"/api/documents/{doc_id}/id-card",
        files={
            "front": ("front.jpg", jpeg, "image/jpeg"),
            "back": ("back.jpg", jpeg, "image/jpeg"),
        },
    )
    assert r.status_code == 201, r.text
    page = r.json()
    assert (page["width"], page["height"]) == (1654, 2339)
    assert page["position"] == 0
    assert page["corners"][0] == [0, 0] and page["corners"][2] == [1653, 2338]
    proc = client.get(page["processed_url"])
    assert proc.status_code == 200 and proc.headers["content-type"] == "image/jpeg"
    arr = np.asarray(Image.open(io.BytesIO(proc.content)).convert("RGB"))
    assert arr.shape[:2] == (2339, 1654)
    assert arr.mean() > 150  # nền giấy trắng + 2 thẻ
    # phần giữa 2 thẻ là nền trắng
    assert arr[2339 // 2 - 5 : 2339 // 2 + 5, 60:120].mean() > 235

    detail = client.get(f"/api/documents/{doc_id}").json()
    assert detail["page_count"] == 1

    # file không phải ảnh → 400; thiếu 1 mặt → 422
    bad = client.post(
        f"/api/documents/{doc_id}/id-card",
        files={"front": ("a.txt", b"hello", "text/plain"), "back": ("b.jpg", jpeg, "image/jpeg")},
    )
    assert bad.status_code == 400
    missing = client.post(
        f"/api/documents/{doc_id}/id-card", files={"front": ("a.jpg", jpeg, "image/jpeg")}
    )
    assert missing.status_code == 422

    other = TestClient(app)
    try:
        r = other.post(
            f"/api/documents/{doc_id}/id-card",
            files={"front": ("a.jpg", jpeg, "image/jpeg"), "back": ("b.jpg", jpeg, "image/jpeg")},
        )
        assert r.status_code == 404
    finally:
        other.close()

    assert client.delete(f"/api/documents/{doc_id}").status_code == 200
