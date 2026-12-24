"""Cấu hình đường dẫn và giới hạn cho ViScan."""
from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "ViScan"
APP_VERSION = "0.2.0"

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("VISCAN_DATA_DIR") or (BASE_DIR / "data")).resolve()
ORIGINALS_DIR = DATA_DIR / "originals"
PAGES_DIR = DATA_DIR / "pages"
EXPORTS_DIR = DATA_DIR / "exports"
DB_PATH = DATA_DIR / "viscan.db"

STATIC_DIR = Path(__file__).resolve().parent / "static"
ASSETS_DIR = Path(__file__).resolve().parent / "assets"
FONT_REGULAR = ASSETS_DIR / "NotoSans-Regular.ttf"  # font hỗ trợ tiếng Việt (watermark, lớp chữ PDF)
FONT_BOLD = ASSETS_DIR / "NotoSans-Bold.ttf"

# Ngôn ngữ OCR (Tesseract). Cần gói traineddata tương ứng (Docker đã cài vie + eng).
OCR_LANG = os.environ.get("VISCAN_OCR_LANG") or "vie+eng"

MAX_UPLOAD_BYTES = 40 * 1024 * 1024  # 40 MB mỗi ảnh
MAX_IMAGE_PIXELS = 120_000_000  # chặn ảnh quá khổ (decompression bomb)


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, "") or default)
    except ValueError:
        return default


# Cạnh dài tối đa (px) của ảnh gốc được lưu lại. Ảnh điện thoại 12–48 MP sẽ được thu nhỏ
# về mức này để xử lý nhanh và không tốn RAM. Đặt VISCAN_MAX_SIDE=0 để giữ nguyên kích thước.
# Gợi ý: máy yếu / hosting free (Render 512 MB RAM, 0.1 CPU) nên đặt 2000–2400.
MAX_STORED_SIDE = _env_int("VISCAN_MAX_SIDE", 3200)


def ensure_dirs() -> None:
    for folder in (DATA_DIR, ORIGINALS_DIR, PAGES_DIR, EXPORTS_DIR):
        folder.mkdir(parents=True, exist_ok=True)
