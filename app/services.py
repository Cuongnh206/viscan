"""Nghiệp vụ chính của ViScan: tạo trang scan, xử lý ảnh, quản lý tài liệu, xuất PDF."""
from __future__ import annotations

import io
import json
import re
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pymupdf as fitz  # PyMuPDF
from PIL import Image, ImageDraw, ImageFont, ImageOps, UnidentifiedImageError

from . import config, ocr, repository as repo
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
# Các khổ giấy chuẩn cho PDF (portrait, điểm). ViScan tự chọn khổ theo tỉ lệ trang —
# người dùng không cần chỉnh gì.
PAPER_STANDARDS: tuple[tuple[str, float, float, float], ...] = (
    # (tên, rộng, cao, sai số tỉ lệ dài/ngắn cho phép)
    ("A4", 595.28, 841.89, 0.035),   # cả họ khổ A (A3/A4/A5/A6…) đều ~1.414 → dùng A4
    ("Letter", 612.0, 792.0, 0.025),
    ("Legal", 612.0, 1008.0, 0.04),
)
# Chất lượng xuất PDF: (chất lượng JPEG, chiều rộng tối đa px — None = giữ nguyên)
PDF_QUALITIES: dict[str, tuple[int, int | None]] = {
    "small": (55, 1000),
    "medium": (75, 1600),
    "high": (90, None),
}
ID_CARD_CANVAS = (1654, 2339)  # A4 @ 200 dpi (rộng × cao) cho trang ghép CCCD/CMND
LONG_IMAGE_MAX_HEIGHT = 28_000  # giới hạn chiều cao ảnh dài để không tốn quá nhiều RAM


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
        "has_text": bool((row.get("ocr_text") or "").strip()),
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
        "has_text": bool(row.get("has_text")),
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


def list_documents(owner_id: str, q: str = "", sort: str = "updated") -> list[dict]:
    if sort not in ("updated", "created", "title", "pages"):
        sort = "updated"
    return [serialize_document_summary(row) for row in repo.list_documents(owner_id, q=q, sort=sort)]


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
    _clear_old_exports(doc_id)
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


def _render_page(
    page_id: str, corners: np.ndarray, filter_name: str, owner_id: str, clear_ocr: bool = False
) -> dict:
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
    fields: dict[str, Any] = {
        "corners": corners_json,
        "filter": filter_name,
        "processed_file": processed_file,
        "updated_at": now,
    }
    if clear_ocr:
        # Đổi vùng cắt → toạ độ chữ cũ không còn đúng, cần nhận dạng lại khi muốn tìm kiếm
        fields.update({"ocr_text": "", "ocr_json": ""})
    repo.update_page(page_id, fields)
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
        return _render_page(page_id, pts, chosen_filter, owner_id)
    pts = _validate_corners(corners, row["width"], row["height"])
    old_pts = order_points(np.asarray(json.loads(row["corners"]), dtype=np.float32))
    changed = not np.allclose(pts, old_pts, atol=0.5)
    return _render_page(page_id, pts, chosen_filter, owner_id, clear_ocr=changed)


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
            "ocr_text": "",
            "ocr_json": "",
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


def reorder_page(page_id: str, position: Any, owner_id: str) -> list[dict]:
    """Kéo-thả: chuyển trang tới vị trí bất kỳ (0-based) trong tài liệu."""
    try:
        pos = int(position)
    except (TypeError, ValueError) as exc:
        raise ServiceError("Vị trí trang không hợp lệ.", 422) from exc
    row = _require_page(page_id, owner_id)
    if not repo.reorder_page(row["document_id"], page_id, pos):
        raise ServiceError("Không tìm thấy trang.", 404)
    repo.touch_document(row["document_id"], now_iso())
    return [serialize_page(p) for p in repo.list_pages(row["document_id"])]


def process_all_pages(doc_id: str, filter_name: str | None, owner_id: str) -> dict:
    """Áp cùng một bộ lọc cho toàn bộ trang trong tài liệu (giữ nguyên góc cắt từng trang)."""
    _require_document(doc_id, owner_id)
    chosen = _validate_filter(filter_name, DEFAULT_FILTER)
    pages = repo.list_pages(doc_id)
    if not pages:
        raise ServiceError("Tài liệu chưa có trang nào.", 409)
    for page in pages:
        process_page(page["id"], None, chosen, owner_id)
    return get_document_detail(doc_id, owner_id)


def delete_page(page_id: str, owner_id: str) -> None:
    _require_page(page_id, owner_id)
    removed = repo.delete_page(page_id)
    if removed is None:
        raise ServiceError("Không tìm thấy trang.", 404)
    _safe_unlink(config.ORIGINALS_DIR / removed["original_file"])
    _safe_unlink(config.PAGES_DIR / removed["processed_file"])
    repo.touch_document(removed["document_id"], now_iso())


# ------------------------------- OCR -------------------------------


def _require_ocr() -> None:
    if not ocr.is_available():
        raise ServiceError(ocr.status()["message"], 503)


def _parse_ocr_json(raw: str | None) -> dict:
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def get_page_text(page_id: str, owner_id: str) -> dict:
    row = _require_page(page_id, owner_id)
    text = row.get("ocr_text") or ""
    data = _parse_ocr_json(row.get("ocr_json"))
    return {"page_id": page_id, "text": text, "has_text": bool(text.strip()), "lines": data.get("lines") or []}


def ocr_page(page_id: str, owner_id: str, force: bool = True) -> dict:
    """Nhận dạng chữ trên trang đã xử lý, lưu văn bản + toạ độ dòng vào DB."""
    _require_ocr()
    row = _require_page(page_id, owner_id)
    if not force and (row.get("ocr_text") or "").strip():
        return {"page": serialize_page(row), "text": row["ocr_text"], "has_text": True, "recognized": False}
    path = _ensure_processed(row, owner_id)
    row = _require_page(page_id, owner_id)
    try:
        result = ocr.recognize(path)
    except Exception as exc:  # TesseractError, thiếu ngôn ngữ, ảnh lỗi...
        raise ServiceError("Không nhận dạng được chữ trên trang này. Hãy thử lại hoặc đổi bộ lọc.", 500) from exc
    text = (result.get("text") or "").strip()
    payload = {
        "lines": result.get("lines") or [],
        "width": int(result.get("width") or row["width"]),
        "height": int(result.get("height") or row["height"]),
    }
    now = now_iso()
    repo.update_page(
        page_id,
        {"ocr_text": text, "ocr_json": json.dumps(payload, ensure_ascii=False), "updated_at": now},
    )
    repo.touch_document(row["document_id"], now)
    fresh = _require_page(page_id, owner_id)
    return {"page": serialize_page(fresh), "text": text, "has_text": bool(text), "recognized": True}


def ocr_document(doc_id: str, owner_id: str, force: bool = False) -> dict:
    """Nhận dạng chữ cho toàn bộ trang chưa có văn bản (hoặc tất cả nếu force=True)."""
    _require_ocr()
    _require_document(doc_id, owner_id)
    pages = repo.list_pages(doc_id)
    recognized = 0
    skipped = 0
    failed = 0
    first_error: str | None = None
    for page in pages:
        if not force and (page.get("ocr_text") or "").strip():
            skipped += 1
            continue
        try:
            ocr_page(page["id"], owner_id, force=True)
            recognized += 1
        except ServiceError as exc:
            failed += 1
            first_error = first_error or exc.message
    detail = get_document_detail(doc_id, owner_id)
    return {
        "document": detail,
        "recognized": recognized,
        "skipped": skipped,
        "failed": failed,
        "error": first_error,
    }


# --------------------------- ghép CCCD / CMND ---------------------------


def _rounded_mask(width: int, height: int, radius: int) -> np.ndarray:
    mask = np.zeros((height, width), dtype=np.uint8)
    r = max(1, int(min(radius, width // 2, height // 2)))
    cv2.rectangle(mask, (r, 0), (width - 1 - r, height - 1), 255, -1)
    cv2.rectangle(mask, (0, r), (width - 1, height - 1 - r), 255, -1)
    for cx, cy in ((r, r), (width - 1 - r, r), (width - 1 - r, height - 1 - r), (r, height - 1 - r)):
        cv2.circle(mask, (cx, cy), r, 255, -1)
    return mask


def _paste_card(canvas: np.ndarray, card: np.ndarray, x0: int, y0: int) -> None:
    """Dán thẻ bo góc + bóng đổ mềm lên nền trắng (chỉ xử lý trong vùng bao quanh thẻ cho nhanh)."""
    nh, nw = card.shape[:2]
    radius = max(14, int(min(nw, nh) * 0.055))
    mask = _rounded_mask(nw, nh, radius)
    pad = 48
    big_h, big_w = canvas.shape[:2]
    ry0, ry1 = max(0, y0 - pad), min(big_h, y0 + nh + pad + 16)
    rx0, rx1 = max(0, x0 - pad), min(big_w, x0 + nw + pad)
    shadow = np.zeros((ry1 - ry0, rx1 - rx0), np.float32)
    sy0 = max(0, y0 + 12 - ry0)
    sx0 = max(0, x0 - rx0)
    hh = min(nh, shadow.shape[0] - sy0)
    ww = min(nw, shadow.shape[1] - sx0)
    if hh > 0 and ww > 0:
        shadow[sy0 : sy0 + hh, sx0 : sx0 + ww] = mask[:hh, :ww].astype(np.float32) / 255.0
    shadow = cv2.GaussianBlur(shadow, (0, 0), 14)
    region = canvas[ry0:ry1, rx0:rx1].astype(np.float32)
    region -= shadow[:, :, None] * 85.0
    canvas[ry0:ry1, rx0:rx1] = np.clip(region, 0, 255).astype(np.uint8)
    sub = canvas[y0 : y0 + nh, x0 : x0 + nw].astype(np.float32)
    alpha = (mask.astype(np.float32) / 255.0)[:, :, None]
    canvas[y0 : y0 + nh, x0 : x0 + nw] = (card.astype(np.float32) * alpha + sub * (1.0 - alpha)).astype(np.uint8)


def _card_from_bytes(data: bytes) -> np.ndarray:
    """Giải mã ảnh thẻ; tự cắt phối cảnh nếu phát hiện được viền thẻ, không thì giữ nguyên ảnh."""
    img = _decode_image(data)
    height, width = img.shape[:2]
    try:
        corners = detect_document_corners(img)
        pts = order_points(corners)
        area = float(polygon_area(pts))
        if is_convex_clockwise(pts) and 0.12 * width * height <= area <= 0.985 * width * height:
            warped = warp_document(img, pts)
            if warped.shape[0] >= 80 and warped.shape[1] >= 80:
                return warped
    except Exception:
        pass
    return img


def _compose_id_card(front: np.ndarray, back: np.ndarray) -> np.ndarray:
    """Ghép mặt trước + mặt sau giấy tờ lên một trang A4 nền trắng."""
    width, height = ID_CARD_CANVAS
    canvas = np.full((height, width, 3), 255, np.uint8)
    target_w = int(width * 0.74)
    max_h = int(height * 0.30)
    centers_y = (int(height * 0.30), int(height * 0.66))
    for card, center_y in zip((front, back), centers_y):
        ch, cw = card.shape[:2]
        scale = min(target_w / float(cw), max_h / float(ch))
        nw, nh = max(1, int(round(cw * scale))), max(1, int(round(ch * scale)))
        resized = cv2.resize(card, (nw, nh), interpolation=cv2.INTER_AREA)
        _paste_card(canvas, resized, (width - nw) // 2, center_y - nh // 2)
    return canvas


def create_id_card_page(
    doc_id: str, front_bytes: bytes, back_bytes: bytes, owner_id: str, filter_name: str | None = None
) -> dict:
    """Tạo một trang mới ghép mặt trước + mặt sau CCCD/CMND (hoặc danh thiếp, bằng lái...)."""
    _require_document(doc_id, owner_id)
    chosen_filter = _validate_filter(filter_name, DEFAULT_FILTER)
    front = _card_from_bytes(front_bytes)
    back = _card_from_bytes(back_bytes)
    composed = _compose_id_card(front, back)
    height, width = composed.shape[:2]

    page_id = _new_id()
    original_file = f"{page_id}_{_new_id()[:6]}.jpg"
    _write_jpeg(config.ORIGINALS_DIR / original_file, composed, quality=95)
    try:
        processed = apply_filter(composed, chosen_filter)
    except Exception:
        _safe_unlink(config.ORIGINALS_DIR / original_file)
        raise
    ext = processed_extension(chosen_filter)
    processed_file = f"{page_id}.{ext}"
    _write_processed(config.PAGES_DIR / processed_file, processed, chosen_filter)

    now = now_iso()
    corners = [[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]]
    record = {
        "id": page_id,
        "document_id": doc_id,
        "position": repo.next_position(doc_id),
        "original_file": original_file,
        "processed_file": processed_file,
        "width": width,
        "height": height,
        "corners": json.dumps(corners),
        "filter": chosen_filter,
        "created_at": now,
        "updated_at": now,
    }
    repo.create_page(record)
    repo.touch_document(doc_id, now)
    return serialize_page(record)


# ------------------------------- xuất file -------------------------------


def detect_paper_size(width: int, height: int) -> tuple[float, float, str]:
    """Tự chọn khổ giấy PDF (điểm) theo tỉ lệ trang, không cần người dùng chỉnh.

    - Trang có tỉ lệ khổ A (tài liệu thông thường) → A4 (xoay ngang nếu ảnh nằm ngang).
    - Tỉ lệ Letter / Legal → đúng khổ đó.
    - Còn lại (hoá đơn dài, ảnh chụp, thiệp, trang vuông…) → khổ tự động theo đúng tỉ lệ ảnh,
      cạnh dài bằng A4 (841.89 pt) để không bị viền trắng thừa hay bóp méo nội dung.
    """
    if width <= 0 or height <= 0:
        return A4_PORTRAIT[0], A4_PORTRAIT[1], "A4"
    landscape = width > height
    short_px, long_px = (height, width) if landscape else (width, height)
    ratio = long_px / float(short_px)
    for name, pw, ph, tol in PAPER_STANDARDS:
        if abs(ratio - ph / pw) <= tol:
            return (ph, pw, name) if landscape else (pw, ph, name)
    long_pt = A4_PORTRAIT[1]
    short_pt = max(140.0, min(long_pt, long_pt * short_px / float(long_px)))
    if landscape:
        return long_pt, short_pt, "Tự động"
    return short_pt, long_pt, "Tự động"


def _safe_filename(title: str, doc_id: str) -> str:
    name = re.sub(r'[\\/:*?"<>|\r\n\t]+', " ", title or "")
    name = re.sub(r"\s+", " ", name).strip(" .")
    name = name[:80].strip()
    return name or f"tai-lieu-{doc_id[:6]}"


def _export_path(doc_id: str, kind: str, suffix: str) -> Path:
    return config.EXPORTS_DIR / f"{doc_id}-{kind}-{_new_id()}{suffix}"


def _clear_old_exports(doc_id: str, keep: Path | None = None) -> None:
    """Dọn các file xuất cũ của tài liệu (tránh đầy ổ đĩa)."""
    for path in config.EXPORTS_DIR.glob(f"{doc_id}-*"):
        if keep is not None and path == keep:
            continue
        if path.suffix.lower() in (".pdf", ".zip", ".jpg", ".png"):
            _safe_unlink(path)
    _safe_unlink(config.EXPORTS_DIR / f"{doc_id}.pdf")  # bản đặt tên cũ


def _ensure_processed(page_row: dict, owner_id: str) -> Path:
    path = config.PAGES_DIR / page_row["processed_file"]
    if path.is_file():
        return path
    # dữ liệu ảnh bị thiếu → dựng lại từ ảnh gốc
    rewritten = process_page(page_row["id"], None, None, owner_id)
    return config.PAGES_DIR / _require_page(rewritten["id"], owner_id)["processed_file"]


def _make_watermark_png(text: str) -> bytes:
    """Tạo lớp watermark chữ chéo, mờ, lặp đều trên khổ A4 (PNG trong suốt)."""
    width, height = 1240, 1754
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    font_path = config.FONT_BOLD if config.FONT_BOLD.is_file() else config.FONT_REGULAR
    try:
        font = ImageFont.truetype(str(font_path), 84)
    except OSError:
        font = ImageFont.load_default()
    probe = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    bbox = probe.textbbox((0, 0), text, font=font)
    tw, th = max(1, bbox[2] - bbox[0]), max(1, bbox[3] - bbox[1])
    tile = Image.new("RGBA", (tw + 80, th + 60), (0, 0, 0, 0))
    ImageDraw.Draw(tile).text((40 - bbox[0], 30 - bbox[1]), text, font=font, fill=(30, 64, 175, 255))
    tile = tile.rotate(32, expand=True, resample=Image.Resampling.BICUBIC)
    tw2, th2 = tile.size
    step_x, step_y = tw2 + 120, th2 + 170
    row = 0
    y = -th2
    while y < height + step_y:
        offset = (row % 2) * (step_x // 2)
        x = -tw2 - offset
        while x < width + step_x:
            overlay.alpha_composite(tile, (int(x), int(y)))
            x += step_x
        y += step_y
        row += 1
    alpha = overlay.getchannel("A").point(lambda a: int(a * 0.16))
    overlay.putalpha(alpha)
    buf = io.BytesIO()
    overlay.save(buf, format="PNG")
    return buf.getvalue()


def _insert_invisible_text(page: "fitz.Page", page_row: dict, x0: float, y0: float, scale: float) -> int:
    """Chèn lớp chữ ẩn (render_mode=3) từ kết quả OCR để PDF có thể tìm kiếm / copy văn bản."""
    data = _parse_ocr_json(page_row.get("ocr_json"))
    lines = data.get("lines") or []
    if not lines:
        return 0
    ocr_w = float(data.get("width") or page_row["width"]) or 1.0
    ocr_h = float(data.get("height") or page_row["height"]) or 1.0
    sx = float(page_row["width"]) / ocr_w
    sy = float(page_row["height"]) / ocr_h
    font_path = str(config.FONT_REGULAR) if config.FONT_REGULAR.is_file() else None
    inserted = 0
    for line in lines:
        text = str(line.get("text") or "").strip()
        if not text:
            continue
        try:
            lx = x0 + float(line.get("x", 0)) * sx * scale
            ly = y0 + (float(line.get("y", 0)) + float(line.get("h", 10))) * sy * scale
            fontsize = max(3.5, float(line.get("h", 10)) * sy * scale * 0.82)
        except (TypeError, ValueError):
            continue
        kwargs: dict[str, Any] = {"fontsize": fontsize, "color": (0, 0, 0), "render_mode": 3}
        if font_path:
            kwargs.update(fontname="viscan-noto", fontfile=font_path)
        else:
            kwargs.update(fontname="helv")
        try:
            page.insert_text((lx, ly), text, **kwargs)
            inserted += 1
        except Exception:
            continue
    return inserted


def export_pdf(
    doc_id: str,
    owner_id: str,
    quality: str = "high",
    password: str = "",
    watermark: str = "",
    searchable: bool = True,
) -> tuple[Path, str]:
    """Ghép các trang đã xử lý thành PDF khổ A4.

    - quality   : small | medium | high (nhỏ gọn / vừa / chất lượng cao)
    - password  : đặt mật khẩu mở PDF (4–64 ký tự), rỗng = không khoá
    - watermark : chữ watermark chéo, mờ (tuỳ chọn)
    - searchable: chèn lớp chữ ẩn từ OCR để tìm kiếm / copy được trong PDF
    """
    doc_row = _require_document(doc_id, owner_id)
    pages = repo.list_pages(doc_id)
    if not pages:
        raise ServiceError("Tài liệu chưa có trang nào để xuất PDF.", 409)
    if quality not in PDF_QUALITIES:
        raise ServiceError("Chất lượng PDF không hợp lệ.", 422)
    password = (password or "").strip()
    if password and not (4 <= len(password) <= 64):
        raise ServiceError("Mật khẩu PDF cần từ 4 đến 64 ký tự.", 422)
    mark_text = re.sub(r"\s+", " ", watermark or "").strip()[:60]
    jpeg_quality, max_width = PDF_QUALITIES[quality]
    watermark_png = _make_watermark_png(mark_text) if mark_text else None

    pdf = fitz.open()
    out_path: Path | None = None
    try:
        toc = []
        for index, page_row in enumerate(pages):
            path = _ensure_processed(page_row, owner_id)
            page_row = _require_page(page_row["id"], owner_id)
            img = _read_image_file(path)
            height, width = img.shape[:2]
            if max_width and width > max_width:
                ratio = max_width / float(width)
                img = cv2.resize(
                    img, (max_width, max(1, int(round(height * ratio)))), interpolation=cv2.INTER_AREA
                )
                height, width = img.shape[:2]
            ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, int(jpeg_quality)])
            if not ok:
                raise ServiceError("Không mã hoá được ảnh để xuất PDF.", 500)
            jpeg_bytes = buf.tobytes()

            # Khổ giấy tự động theo tỉ lệ từng trang (A4 / Letter / Legal / khổ theo nội dung)
            page_w, page_h, _paper = detect_paper_size(width, height)
            page = pdf.new_page(width=page_w, height=page_h)
            scale = min(page_w / float(width), page_h / float(height))
            draw_w, draw_h = width * scale, height * scale
            x0 = (page_w - draw_w) / 2.0
            y0 = (page_h - draw_h) / 2.0
            rect = fitz.Rect(x0, y0, x0 + draw_w, y0 + draw_h)
            page.insert_image(rect, stream=jpeg_bytes)
            if watermark_png is not None:
                page.insert_image(
                    fitz.Rect(0, 0, page_w, page_h),
                    stream=watermark_png,
                    overlay=True,
                    keep_proportion=False,
                )
            if searchable:
                _insert_invisible_text(page, page_row, x0, y0, scale)
            toc.append([1, f"Trang {index + 1}", index + 1])

        pdf.set_metadata(
            {
                "title": doc_row["title"],
                "creator": config.APP_NAME,
                "producer": config.APP_NAME,
            }
        )
        pdf.set_toc(toc)
        out_path = _export_path(doc_id, "pdf", ".pdf")
        if password:
            permissions = int(fitz.PDF_PERM_PRINT | fitz.PDF_PERM_PRINT_HQ | fitz.PDF_PERM_COPY | fitz.PDF_PERM_ACCESSIBILITY)
            pdf.save(
                str(out_path),
                garbage=3,
                deflate=True,
                encryption=fitz.PDF_ENCRYPT_AES_256,
                owner_pw=f"{password}-{doc_id}",
                user_pw=password,
                permissions=permissions,
            )
        else:
            pdf.save(str(out_path), garbage=3, deflate=True)
    finally:
        pdf.close()

    _clear_old_exports(doc_id, keep=out_path)
    return out_path, f"{_safe_filename(doc_row['title'], doc_id)}.pdf"


def export_zip(doc_id: str, owner_id: str) -> tuple[Path, str]:
    """Đóng gói ảnh các trang đã xử lý thành file ZIP (kèm văn bản OCR nếu có)."""
    doc_row = _require_document(doc_id, owner_id)
    pages = repo.list_pages(doc_id)
    if not pages:
        raise ServiceError("Tài liệu chưa có trang nào để xuất ảnh.", 409)
    out_path = _export_path(doc_id, "zip", ".zip")
    texts: list[str] = []
    try:
        with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            for i, page_row in enumerate(pages, start=1):
                path = _ensure_processed(page_row, owner_id)
                zf.write(path, arcname=f"trang-{i:02d}{path.suffix.lower()}")
                text = (_require_page(page_row["id"], owner_id).get("ocr_text") or "").strip()
                if text:
                    texts.append(f"--- Trang {i} ---\n{text}")
            if texts:
                zf.writestr("van-ban-ocr.txt", "\n\n".join(texts) + "\n")
    except Exception:
        _safe_unlink(out_path)
        raise
    _clear_old_exports(doc_id, keep=out_path)
    return out_path, f"{_safe_filename(doc_row['title'], doc_id)}-anh.zip"


def export_long_image(doc_id: str, owner_id: str, width: int = 1080) -> tuple[Path, str]:
    """Nối tất cả trang đã xử lý thành một ảnh dài (JPG) để chia sẻ nhanh trên điện thoại."""
    doc_row = _require_document(doc_id, owner_id)
    pages = repo.list_pages(doc_id)
    if not pages:
        raise ServiceError("Tài liệu chưa có trang nào để tạo ảnh dài.", 409)
    try:
        target_w = int(width)
    except (TypeError, ValueError):
        target_w = 1080
    target_w = max(480, min(2000, target_w))
    images: list[np.ndarray] = []
    for page_row in pages:
        path = _ensure_processed(page_row, owner_id)
        images.append(_read_image_file(path))
    gap = 16
    while True:
        scaled = [
            cv2.resize(
                img,
                (target_w, max(1, int(round(img.shape[0] * target_w / float(img.shape[1]))))),
                interpolation=cv2.INTER_AREA,
            )
            for img in images
        ]
        total_h = sum(s.shape[0] for s in scaled) + gap * (len(scaled) - 1)
        if total_h <= LONG_IMAGE_MAX_HEIGHT or target_w <= 320:
            break
        target_w = int(target_w * 0.9)
    canvas = np.full((total_h, target_w, 3), 255, np.uint8)
    y = 0
    for s in scaled:
        canvas[y : y + s.shape[0], :] = s
        y += s.shape[0] + gap
    out_path = _export_path(doc_id, "long", ".jpg")
    try:
        _write_jpeg(out_path, canvas, quality=85)
    except Exception:
        _safe_unlink(out_path)
        raise
    _clear_old_exports(doc_id, keep=out_path)
    return out_path, f"{_safe_filename(doc_row['title'], doc_id)}-anh-dai.jpg"
