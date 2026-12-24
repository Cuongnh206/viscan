"""Nghiệp vụ chính của ViScan: tạo trang scan, xử lý ảnh, quản lý tài liệu, xuất PDF."""
from __future__ import annotations

import io
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pymupdf as fitz  # PyMuPDF
from PIL import Image, ImageOps, UnidentifiedImageError

from . import config, repository as repo
from .cv import (
    DEFAULT_FILTER,
    FILTERS,
    apply_filter,
    detect_document_corners,
    is_convex_clockwise,
    order_points,
    polygon_area,
    processed_extension,
    rotate_corners,
    warp_document,
)

try:  # Tuỳ chọn: đọc ảnh HEIC/HEIF từ iPhone nếu đã cài pillow-heif
    import pillow_heif

    pillow_heif.register_heif_opener()
except Exception:  # pragma: no cover - không bắt buộc
    pass

Image.MAX_IMAGE_PIXELS = config.MAX_IMAGE_PIXELS

A4_PORTRAIT = (595.28, 841.89)  # điểm (pt)
PDF_JPEG_QUALITY = 90


class ServiceError(Exception):
    """Lỗi nghiệp vụ có thông điệp tiếng Việt thân thiện với người dùng."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def _new_id() -> str:
    return uuid.uuid4().hex[:12]


# ------------------------- đọc / ghi ảnh -------------------------


def _decode_image(data: bytes) -> np.ndarray:
    """Giải mã bytes ảnh → BGR uint8 (tự xoay theo EXIF, nền trắng cho PNG trong suốt)."""
    if not data:
        raise ServiceError("File rỗng hoặc không đọc được.", 400)
    try:
        with Image.open(io.BytesIO(data)) as im:
            if im.width * im.height > config.MAX_IMAGE_PIXELS:
                raise ServiceError("Ảnh có độ phân giải quá lớn (tối đa ~120 megapixel).", 413)
            im = ImageOps.exif_transpose(im)
            if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
                rgba = im.convert("RGBA")
                bg = Image.new("RGB", rgba.size, (255, 255, 255))
                bg.paste(rgba, mask=rgba.split()[-1])
                im = bg
            elif im.mode != "RGB":
                im = im.convert("RGB")
            # Thu nhỏ ảnh quá lớn để tiết kiệm RAM/thời gian xử lý (toạ độ góc vẫn tính theo ảnh đã lưu)
            max_side = config.MAX_STORED_SIDE
            if max_side > 0 and max(im.size) > max_side:
                ratio = max_side / float(max(im.size))
                new_size = (max(1, int(round(im.width * ratio))), max(1, int(round(im.height * ratio))))
                im = im.resize(new_size, Image.Resampling.LANCZOS)
            rgb = np.asarray(im)
            if rgb.ndim != 3 or rgb.shape[0] < 2 or rgb.shape[1] < 2:
                raise ServiceError("Ảnh quá nhỏ hoặc không hợp lệ.", 400)
            rgb = np.ascontiguousarray(rgb)
    except ServiceError:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as exc:
        raise ServiceError("Không đọc được ảnh. Hãy chọn file JPG, PNG, WEBP hoặc HEIC.", 400) from exc
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)


def _read_image_file(path: Path) -> np.ndarray:
    try:
        buf = np.fromfile(str(path), dtype=np.uint8)
    except OSError as exc:
        raise ServiceError("Không tìm thấy ảnh gốc của trang.", 500) from exc
    img = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    if img is None:
        raise ServiceError("Không đọc được ảnh gốc của trang.", 500)
    return img


def _write_jpeg(path: Path, img: np.ndarray, quality: int = 95) -> None:
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, int(quality)])
    if not ok:
        raise ServiceError("Không mã hoá được ảnh JPEG.", 500)
    path.write_bytes(buf.tobytes())


def _write_png(path: Path, img: np.ndarray) -> None:
    ok, buf = cv2.imencode(".png", img, [cv2.IMWRITE_PNG_COMPRESSION, 6])
    if not ok:
        raise ServiceError("Không mã hoá được ảnh PNG.", 500)
    path.write_bytes(buf.tobytes())


def _write_processed(path: Path, img: np.ndarray, filter_name: str) -> None:
    if path.suffix.lower() == ".png":
        _write_png(path, img)
    else:
        _write_jpeg(path, img, quality=92)


def _safe_unlink(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass


# --------------------------- tuần tự hoá ---------------------------


def serialize_page(row: dict) -> dict:
    version = row["updated_at"]
    corners = json.loads(row["corners"])
    return {
        "id": row["id"],
        "document_id": row["document_id"],
        "position": row["position"],
        "width": row["width"],
        "height": row["height"],
        "filter": row["filter"],
        "corners": [[round(float(x), 2), round(float(y), 2)] for x, y in corners],
        "original_url": f"/media/originals/{row['original_file']}?v={version}",
        "processed_url": f"/media/pages/{row['processed_file']}?v={version}",
        "updated_at": version,
    }


def serialize_document_summary(row: dict) -> dict:
    first = repo.first_page(row["id"])
    return {
        "id": row["id"],
        "title": row["title"],
        "page_count": int(row.get("page_count", 0)),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "thumbnail_url": serialize_page(first)["processed_url"] if first else None,
    }


def serialize_document_detail(row: dict) -> dict:
    pages = [serialize_page(p) for p in repo.list_pages(row["id"])]
    first = pages[0] if pages else None
    return {
        "id": row["id"],
        "title": row["title"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "page_count": len(pages),
        "thumbnail_url": first["processed_url"] if first else None,
        "pages": pages,
    }


# ----------------------------- tài liệu -----------------------------


def _clean_title(title: str | None, doc_id: str | None = None) -> str:
    cleaned = re.sub(r"\s+", " ", (title or "")).strip()
    cleaned = cleaned[:120]
    if not cleaned:
        raise ServiceError("Tên tài liệu không được để trống.", 422)
    return cleaned


def default_title(owner_id: str) -> str:
    base = datetime.now().strftime("Tài liệu %d/%m/%Y")
    if repo.count_documents_with_title(base, owner_id) == 0:
        return base
    for i in range(2, 1000):
        candidate = f"{base} ({i})"
        if repo.count_documents_with_title(candidate, owner_id) == 0:
            return candidate
    return f"{base} ({_new_id()[:4]})"


def create_document(owner_id: str, title: str | None = None) -> dict:
    doc_id = _new_id()
    final_title = _clean_title(title) if title else default_title(owner_id)
    now = now_iso()
    repo.create_document(doc_id, final_title, now, owner_id)
    return serialize_document_detail(repo.get_document(doc_id))


def list_documents(owner_id: str) -> list[dict]:
    return [serialize_document_summary(row) for row in repo.list_documents(owner_id)]


def _require_document(doc_id: str, owner_id: str) -> dict:
    """Chỉ trả về tài liệu thuộc đúng khách truy cập; tài liệu của người khác coi như không tồn tại."""
    doc = repo.get_document(doc_id)
    if doc is None or doc["owner_id"] != owner_id:
        raise ServiceError("Không tìm thấy tài liệu.", 404)
    return doc


def get_document_detail(doc_id: str, owner_id: str) -> dict:
    return serialize_document_detail(_require_document(doc_id, owner_id))


def rename_document(doc_id: str, title: str, owner_id: str) -> dict:
    _require_document(doc_id, owner_id)
    cleaned = _clean_title(title)
    repo.update_document_title(doc_id, cleaned, now_iso(), owner_id)
    return get_document_detail(doc_id, owner_id)


def delete_document(doc_id: str, owner_id: str) -> None:
    _require_document(doc_id, owner_id)
    for page in repo.list_pages(doc_id):
        _safe_unlink(config.ORIGINALS_DIR / page["original_file"])
        _safe_unlink(config.PAGES_DIR / page["processed_file"])
    _safe_unlink(config.EXPORTS_DIR / f"{doc_id}.pdf")
    repo.delete_document(doc_id, owner_id)


# ------------------------------- trang -------------------------------


def _require_page(page_id: str, owner_id: str) -> dict:
    page = repo.get_page(page_id)
    if page is None:
        raise ServiceError("Không tìm thấy trang.", 404)
    _require_document(page["document_id"], owner_id)  # ném 404 nếu trang thuộc tài liệu của người khác
    return page


def _validate_filter(filter_name: str | None, fallback: str) -> str:
    name = filter_name or fallback
    if name not in FILTERS:
        raise ServiceError(
            f"Bộ lọc không hợp lệ: {name!r}. Hỗ trợ: {', '.join(FILTERS)}.", 422
        )
    return name


def _validate_corners(corners: Any, width: int, height: int) -> np.ndarray:
    try:
        arr = np.asarray(corners, dtype=np.float32)
    except (TypeError, ValueError) as exc:
        raise ServiceError("Toạ độ 4 góc không hợp lệ.", 422) from exc
    if arr.shape != (4, 2) or not np.all(np.isfinite(arr)):
        raise ServiceError("Cần đúng 4 điểm góc, mỗi điểm gồm [x, y].", 422)
    arr = arr.copy()
    arr[:, 0] = np.clip(arr[:, 0], 0, width - 1)
    arr[:, 1] = np.clip(arr[:, 1], 0, height - 1)
    pts = order_points(arr)
    if not is_convex_clockwise(pts):
        raise ServiceError("4 góc bị cắt nhau hoặc thẳng hàng. Hãy kéo lại cho đúng hình tài liệu.", 422)
    if polygon_area(pts) < 0.02 * width * height:
        raise ServiceError("Vùng chọn quá nhỏ. Hãy kéo các góc rộng ra.", 422)
    return pts


def _render_page(page_id: str, corners: np.ndarray, filter_name: str, owner_id: str) -> dict:
    """Warp ảnh gốc theo góc rồi áp bộ lọc, lưu file đã xử lý và cập nhật DB."""
    row = _require_page(page_id, owner_id)
    original = _read_image_file(config.ORIGINALS_DIR / row["original_file"])
    try:
        warped = warp_document(original, corners)
    except ValueError as exc:
        raise ServiceError(str(exc) or "Không thể làm phẳng trang với 4 góc này.", 422) from exc
    processed = apply_filter(warped, filter_name)

    ext = processed_extension(filter_name)
    processed_file = f"{page_id}.{ext}"
    _write_processed(config.PAGES_DIR / processed_file, processed, filter_name)
    # dọn file cũ nếu đổi định dạng (vd: jpg -> png khi chọn Đen trắng)
    if row["processed_file"] != processed_file:
        _safe_unlink(config.PAGES_DIR / row["processed_file"])

    now = now_iso()
    corners_json = json.dumps([[round(float(x), 2), round(float(y), 2)] for x, y in corners])
    repo.update_page(
        page_id,
        {"corners": corners_json, "filter": filter_name, "processed_file": processed_file, "updated_at": now},
    )
    repo.touch_document(row["document_id"], now)
    return serialize_page(_require_page(page_id, owner_id))


def create_page(doc_id: str, data: bytes, owner_id: str, filter_name: str | None = None) -> dict:
    """Tạo trang mới từ bytes ảnh: tự phát hiện 4 góc, làm phẳng và áp bộ lọc mặc định."""
    _require_document(doc_id, owner_id)
    chosen_filter = _validate_filter(filter_name, DEFAULT_FILTER)
    original = _decode_image(data)
    height, width = original.shape[:2]

    try:
        corners = detect_document_corners(original)
    except Exception:  # phát hiện lỗi không nên chặn người dùng — quay về toàn ảnh
        corners = np.array([[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]], dtype=np.float32)
    corners = order_points(corners)

    page_id = _new_id()
    original_file = f"{page_id}_{_new_id()[:6]}.jpg"
    _write_jpeg(config.ORIGINALS_DIR / original_file, original, quality=95)

    try:
        warped = warp_document(original, corners)
        processed = apply_filter(warped, chosen_filter)
    except Exception:
        _safe_unlink(config.ORIGINALS_DIR / original_file)
        raise

    ext = processed_extension(chosen_filter)
    processed_file = f"{page_id}.{ext}"
    _write_processed(config.PAGES_DIR / processed_file, processed, chosen_filter)

    now = now_iso()
    record = {
        "id": page_id,
        "document_id": doc_id,
        "position": repo.next_position(doc_id),
        "original_file": original_file,
        "processed_file": processed_file,
        "width": width,
        "height": height,
        "corners": json.dumps([[round(float(x), 2), round(float(y), 2)] for x, y in corners]),
        "filter": chosen_filter,
        "created_at": now,
        "updated_at": now,
    }
    repo.create_page(record)
    repo.touch_document(doc_id, now)
    return serialize_page(record)


def get_page(page_id: str, owner_id: str) -> dict:
    return serialize_page(_require_page(page_id, owner_id))


def process_page(page_id: str, corners: Any, filter_name: str | None, owner_id: str) -> dict:
    row = _require_page(page_id, owner_id)
    chosen_filter = _validate_filter(filter_name, row["filter"])
    if corners is None:
        pts = order_points(np.asarray(json.loads(row["corners"]), dtype=np.float32))
    else:
        pts = _validate_corners(corners, row["width"], row["height"])
    return _render_page(page_id, pts, chosen_filter, owner_id)


def rotate_page(page_id: str, direction: str, owner_id: str) -> dict:
    if direction not in ("cw", "ccw"):
        raise ServiceError("Hướng xoay không hợp lệ.", 422)
    row = _require_page(page_id, owner_id)
    original = _read_image_file(config.ORIGINALS_DIR / row["original_file"])
    height, width = original.shape[:2]
    corners = np.asarray(json.loads(row["corners"]), dtype=np.float32)
    clockwise = direction == "cw"
    rotated = cv2.rotate(original, cv2.ROTATE_90_CLOCKWISE if clockwise else cv2.ROTATE_90_COUNTERCLOCKWISE)
    new_corners = rotate_corners(corners, width, height, clockwise)

    _write_jpeg(config.ORIGINALS_DIR / row["original_file"], rotated, quality=95)
    new_h, new_w = rotated.shape[:2]
    now = now_iso()
    repo.update_page(
        page_id,
        {
            "width": new_w,
            "height": new_h,
            "corners": json.dumps([[round(float(x), 2), round(float(y), 2)] for x, y in new_corners]),
            "updated_at": now,
        },
    )
    return _render_page(page_id, new_corners, row["filter"], owner_id)


def move_page(page_id: str, direction: str, owner_id: str) -> list[dict]:
    if direction not in ("left", "right"):
        raise ServiceError("Hướng di chuyển không hợp lệ.", 422)
    row = _require_page(page_id, owner_id)
    pages = repo.list_pages(row["document_id"])
    ids = [p["id"] for p in pages]
    idx = ids.index(page_id)
    target = idx - 1 if direction == "left" else idx + 1
    if target < 0 or target >= len(pages):
        return [serialize_page(p) for p in pages]
    other = pages[target]
    repo.swap_positions(row["document_id"], page_id, pages[idx]["position"], other["id"], other["position"])
    repo.touch_document(row["document_id"], now_iso())
    return [serialize_page(p) for p in repo.list_pages(row["document_id"])]


def delete_page(page_id: str, owner_id: str) -> None:
    _require_page(page_id, owner_id)
    removed = repo.delete_page(page_id)
    if removed is None:
        raise ServiceError("Không tìm thấy trang.", 404)
    _safe_unlink(config.ORIGINALS_DIR / removed["original_file"])
    _safe_unlink(config.PAGES_DIR / removed["processed_file"])
    repo.touch_document(removed["document_id"], now_iso())


# ------------------------------- PDF -------------------------------


def _safe_filename(title: str, doc_id: str) -> str:
    name = re.sub(r'[\\/:*?"<>|\r\n\t]+', " ", title or "")
    name = re.sub(r"\s+", " ", name).strip(" .")
    name = name[:80].strip()
    return name or f"tai-lieu-{doc_id[:6]}"


def export_pdf(doc_id: str, owner_id: str) -> tuple[Path, str]:
    """Ghép các trang đã xử lý thành PDF khổ A4. Trả về (đường dẫn file, tên file tải xuống)."""
    doc_row = _require_document(doc_id, owner_id)
    pages = repo.list_pages(doc_id)
    if not pages:
        raise ServiceError("Tài liệu chưa có trang nào để xuất PDF.", 409)

    pdf = fitz.open()
    try:
        toc = []
        for index, page_row in enumerate(pages):
            path = config.PAGES_DIR / page_row["processed_file"]
            if not path.is_file():
                # dữ liệu ảnh bị thiếu → dựng lại từ ảnh gốc
                rewritten = process_page(page_row["id"], None, None, owner_id)
                path = config.PAGES_DIR / _require_page(rewritten["id"], owner_id)["processed_file"]
            img = _read_image_file(path)
            height, width = img.shape[:2]
            ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, PDF_JPEG_QUALITY])
            if not ok:
                raise ServiceError("Không mã hoá được ảnh để xuất PDF.", 500)
            jpeg_bytes = buf.tobytes()

            landscape = width > height
            page_w, page_h = (A4_PORTRAIT[1], A4_PORTRAIT[0]) if landscape else A4_PORTRAIT
            page = pdf.new_page(width=page_w, height=page_h)
            scale = min(page_w / float(width), page_h / float(height))
            draw_w, draw_h = width * scale, height * scale
            x0 = (page_w - draw_w) / 2.0
            y0 = (page_h - draw_h) / 2.0
            rect = fitz.Rect(x0, y0, x0 + draw_w, y0 + draw_h)
            page.insert_image(rect, stream=jpeg_bytes)
            toc.append([1, f"Trang {index + 1}", index + 1])

        pdf.set_metadata(
            {
                "title": doc_row["title"],
                "creator": config.APP_NAME,
                "producer": config.APP_NAME,
            }
        )
        pdf.set_toc(toc)
        out_path = config.EXPORTS_DIR / f"{doc_id}.pdf"
        pdf.save(str(out_path), garbage=3, deflate=True)
    finally:
        pdf.close()

    return out_path, f"{_safe_filename(doc_row['title'], doc_id)}.pdf"
