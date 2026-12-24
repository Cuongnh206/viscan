"""OCR (nhận dạng chữ) tuỳ chọn qua Tesseract.

OCR không bắt buộc để app chạy: nếu máy chủ chưa cài Tesseract (hoặc thiếu gói ngôn ngữ),
`is_available()` trả về False và API báo lỗi thân thiện, các tính năng khác vẫn hoạt động.
Docker image của ViScan đã cài sẵn `tesseract-ocr` + `tesseract-ocr-vie` + `tesseract-ocr-eng`.
"""
from __future__ import annotations

import shutil
from functools import lru_cache
from pathlib import Path
from typing import Any

from PIL import Image

from . import config


@lru_cache(maxsize=1)
def _probe() -> tuple[bool, tuple[str, ...]]:
    """Kiểm tra Tesseract + danh sách ngôn ngữ đã cài (chỉ dò một lần mỗi tiến trình)."""
    if shutil.which("tesseract") is None:
        return False, ()
    try:
        import pytesseract

        langs = tuple(sorted(pytesseract.get_languages(config="")))
    except Exception:
        return False, ()
    return bool(langs), langs


def is_available() -> bool:
    return _probe()[0]


def available_languages() -> list[str]:
    return list(_probe()[1])


def languages_param() -> str:
    """Chọn ngôn ngữ OCR có sẵn: ưu tiên tiếng Việt + tiếng Anh."""
    avail = set(available_languages())
    wanted = [part.strip() for part in config.OCR_LANG.split("+") if part.strip()]
    chosen = [lang for lang in wanted if lang in avail]
    if not chosen and "eng" in avail:
        chosen = ["eng"]
    return "+".join(chosen)


def status() -> dict[str, Any]:
    ok, langs = _probe()
    if ok:
        active = languages_param()
        message = f"Sẵn sàng (ngôn ngữ: {active.replace('+', ', ')})"
    else:
        message = (
            "OCR chưa được cài trên máy chủ này. Chạy bằng Docker để có sẵn OCR, hoặc cài Tesseract "
            "(kèm gói tiếng Việt) trên máy rồi khởi động lại app."
        )
    return {
        "available": ok,
        "languages": list(langs),
        "active": languages_param() if ok else "",
        "message": message,
    }


def recognize(image_path: Path | str) -> dict[str, Any]:
    """Nhận dạng chữ trong ảnh, trả về văn bản + toạ độ từng dòng (theo pixel ảnh).

    Kết quả: {"text": str, "width": int, "height": int,
              "lines": [{"text": str, "x": int, "y": int, "w": int, "h": int, "conf": float}]}
    """
    if not is_available():
        raise RuntimeError("Tesseract chưa được cài trên máy chủ.")
    import pytesseract
    from pytesseract import Output

    lang = languages_param() or "eng"
    with Image.open(image_path) as im:
        rgb = im.convert("RGB")
        width, height = rgb.size
        data = pytesseract.image_to_data(
            rgb, lang=lang, output_type=Output.DICT, config="--oem 3 --psm 3"
        )

    grouped: dict[tuple[int, int, int], dict[str, Any]] = {}
    order: list[tuple[int, int, int]] = []
    count = len(data.get("text", []))
    for i in range(count):
        word = (data["text"][i] or "").strip()
        if not word:
            continue
        try:
            conf = float(data["conf"][i])
        except (TypeError, ValueError):
            conf = -1.0
        if conf < 0:
            continue
        key = (int(data["block_num"][i]), int(data["par_num"][i]), int(data["line_num"][i]))
        left = int(data["left"][i])
        top = int(data["top"][i])
        w = int(data["width"][i])
        h = int(data["height"][i])
        entry = grouped.get(key)
        if entry is None:
            entry = {"words": [], "confs": [], "x0": left, "y0": top, "x1": left + w, "y1": top + h}
            grouped[key] = entry
            order.append(key)
        entry["words"].append(word)
        entry["confs"].append(conf)
        entry["x0"] = min(entry["x0"], left)
        entry["y0"] = min(entry["y0"], top)
        entry["x1"] = max(entry["x1"], left + w)
        entry["y1"] = max(entry["y1"], top + h)

    lines: list[dict[str, Any]] = []
    for key in order:
        entry = grouped[key]
        text = " ".join(entry["words"]).strip()
        if not text:
            continue
        confs = entry["confs"]
        lines.append(
            {
                "text": text,
                "x": int(entry["x0"]),
                "y": int(entry["y0"]),
                "w": int(max(1, entry["x1"] - entry["x0"])),
                "h": int(max(1, entry["y1"] - entry["y0"])),
                "conf": round(sum(confs) / len(confs), 1) if confs else 0.0,
            }
        )
    lines.sort(key=lambda ln: (ln["y"], ln["x"]))
    return {
        "text": "\n".join(ln["text"] for ln in lines),
        "width": int(width),
        "height": int(height),
        "lines": lines,
    }
