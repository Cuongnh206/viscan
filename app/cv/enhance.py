"""Các bộ lọc làm sạch / nâng cao ảnh tài liệu sau khi đã làm phẳng.

- original    : giữ nguyên ảnh gốc (chỉ cắt phối cảnh)
- magic_color : khử bóng đổ, cân trắng, tăng tương phản + độ bão hoà, làm nét (giống "Magic Color")
- enhance     : tăng cường nhẹ nhàng, giữ tự nhiên (CLAHE + làm nét)
- lighten     : làm sáng nền giấy, giữ màu tự nhiên (giống "Lighten" của CamScanner)
- print       : tương phản + bão hoà mạnh, nét đậm — hợp để in ra giấy
- grayscale   : ảnh xám đã khử bóng đổ
- bw          : đen trắng nhị phân (Otsu sau khi khử bóng đổ) — nét chữ sắc
"""
from __future__ import annotations

import cv2
import numpy as np

FILTERS: dict[str, str] = {
    "original": "Gốc",
    "magic_color": "Magic Color",
    "enhance": "Tăng cường",
    "lighten": "Làm sáng",
    "print": "In sắc nét",
    "grayscale": "Xám",
    "bw": "Đen trắng",
}
DEFAULT_FILTER = "magic_color"

_LUMA_BGR = np.array([0.114, 0.587, 0.299], dtype=np.float32)


def _luminance(img_f: np.ndarray) -> np.ndarray:
    return img_f @ _LUMA_BGR


def _background(channel: np.ndarray) -> np.ndarray:
    """Ước lượng nền chiếu sáng (illumination) của một kênh màu.

    Thực hiện ở độ phân giải thấp cho nhanh: đóng morphology để "nuốt" nét chữ tối,
    làm mượt rồi phóng to lại.
    """
    h, w = channel.shape[:2]
    target = 384
    s = min(1.0, target / float(max(h, w)))
    if s < 1.0:
        small = cv2.resize(
            channel, (max(1, int(round(w * s))), max(1, int(round(h * s)))), interpolation=cv2.INTER_AREA
        )
    else:
        small = channel
    sh, sw = small.shape[:2]
    k = max(3, int(min(sh, sw) * 0.09)) | 1
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    bg = cv2.morphologyEx(small, cv2.MORPH_CLOSE, kernel)
    bg = cv2.GaussianBlur(bg, (0, 0), k * 0.5)
    if s < 1.0:
        bg = cv2.resize(bg, (w, h), interpolation=cv2.INTER_LINEAR)
    return bg


def _flatten_illumination(bgr: np.ndarray, strength: float = 1.0) -> np.ndarray:
    """Chia ảnh cho nền ước lượng → xoá bóng đổ, đưa giấy về trắng."""
    f = bgr.astype(np.float32)
    out = np.empty_like(f)
    for c in range(3):
        bg = _background(bgr[:, :, c]).astype(np.float32)
        bg = np.maximum(bg, 8.0)
        out[:, :, c] = f[:, :, c] / bg * 255.0
    out = np.clip(out, 0.0, 255.0)
    if strength < 1.0:
        out = f * (1.0 - strength) + out * strength
    return out


def _white_balance(img_f: np.ndarray, strength: float = 0.5) -> np.ndarray:
    """Cân trắng kiểu gray-world (có kiểm soát)."""
    means = img_f.reshape(-1, 3).mean(axis=0)
    target = float(means.mean())
    gains = 1.0 + (target / np.maximum(means, 1.0) - 1.0) * strength
    return np.clip(img_f * gains[None, None, :], 0.0, 255.0)


def _contrast_stretch(img_f: np.ndarray, lo_pct: float = 0.5, hi_pct: float = 99.6) -> np.ndarray:
    """Giãn tương phản theo percentile độ sáng (cùng một ánh xạ cho 3 kênh → không lệch màu)."""
    lum = _luminance(img_f)
    lo, hi = np.percentile(lum, [lo_pct, hi_pct])
    if hi - lo < 8.0:
        return img_f
    scale = 255.0 / float(hi - lo)
    return np.clip((img_f - float(lo)) * scale, 0.0, 255.0)


def _saturation(bgr_u8: np.ndarray, factor: float) -> np.ndarray:
    hsv = cv2.cvtColor(bgr_u8, cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[:, :, 1] = np.clip(hsv[:, :, 1] * factor, 0.0, 255.0)
    return cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)


def _unsharp(img_f: np.ndarray, sigma: float = 1.1, amount: float = 0.45) -> np.ndarray:
    blur = cv2.GaussianBlur(img_f, (0, 0), sigma)
    return np.clip(img_f + (img_f - blur) * amount, 0.0, 255.0)


def _to_u8(img_f: np.ndarray) -> np.ndarray:
    return np.clip(img_f + 0.5, 0.0, 255.0).astype(np.uint8)


def _magic_color(bgr: np.ndarray) -> np.ndarray:
    flat = _flatten_illumination(bgr, 1.0)
    flat = _white_balance(flat, 0.5)
    flat = _contrast_stretch(flat, 0.6, 99.6)
    u8 = _saturation(_to_u8(flat), 1.15)
    return _to_u8(_unsharp(u8.astype(np.float32), sigma=1.1, amount=0.45))


def _enhance(bgr: np.ndarray) -> np.ndarray:
    flat = _flatten_illumination(bgr, 0.65)
    u8 = _to_u8(flat)
    lab = cv2.cvtColor(u8, cv2.COLOR_BGR2LAB)
    l_ch, a_ch, b_ch = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=1.8, tileGridSize=(8, 8))
    l_ch = clahe.apply(l_ch)
    out = cv2.cvtColor(cv2.merge([l_ch, a_ch, b_ch]), cv2.COLOR_LAB2BGR).astype(np.float32)
    return _to_u8(_unsharp(out, sigma=1.0, amount=0.5))


def _lighten(bgr: np.ndarray) -> np.ndarray:
    """Làm sáng nền giấy, giữ màu tự nhiên (gamma + kéo giãn tương phản nhẹ)."""
    flat = _flatten_illumination(bgr, 0.9)
    flat = _white_balance(flat, 0.25)
    x = np.clip(flat, 0.0, 255.0) / 255.0
    x = np.power(x, 0.82) * 255.0
    x = _contrast_stretch(x, 0.8, 99.7)
    u8 = _saturation(_to_u8(x), 1.08)
    return _to_u8(_unsharp(u8.astype(np.float32), sigma=1.0, amount=0.35))


def _print(bgr: np.ndarray) -> np.ndarray:
    """Tương phản + bão hoà mạnh, nét đậm, hợp để in ra giấy."""
    flat = _flatten_illumination(bgr, 1.0)
    flat = _white_balance(flat, 0.55)
    flat = _contrast_stretch(flat, 1.2, 98.6)
    u8 = _saturation(_to_u8(flat), 1.28)
    return _to_u8(_unsharp(u8.astype(np.float32), sigma=1.2, amount=0.7))


def _grayscale(bgr: np.ndarray) -> np.ndarray:
    flat = _flatten_illumination(bgr, 1.0)
    gray = _luminance(flat)
    gray = _contrast_stretch(np.repeat(gray[:, :, None], 3, axis=2), 1.0, 99.5)[:, :, 0]
    gray = _unsharp(gray, sigma=1.0, amount=0.4)
    g8 = _to_u8(gray)
    return cv2.cvtColor(g8, cv2.COLOR_GRAY2BGR)


def _black_white(bgr: np.ndarray) -> np.ndarray:
    flat = _flatten_illumination(bgr, 1.0)
    gray = _luminance(flat)
    gray = _contrast_stretch(np.repeat(gray[:, :, None], 3, axis=2), 1.5, 98.5)[:, :, 0]
    gray = cv2.GaussianBlur(gray, (0, 0), 0.9)
    g8 = _to_u8(gray)
    g8 = cv2.medianBlur(g8, 3)
    thresh, _ = cv2.threshold(g8, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    # Nâng ngưỡng nhẹ để giữ các nét mảnh, mờ (giấy sau khử bóng đổ vẫn ~250 nên không bị nhiễu nền)
    thresh = min(235.0, float(thresh) + 6.0)
    _, bw = cv2.threshold(g8, thresh, 255, cv2.THRESH_BINARY)
    return cv2.cvtColor(bw, cv2.COLOR_GRAY2BGR)


_IMPL = {
    "original": lambda bgr: bgr.copy(),
    "magic_color": _magic_color,
    "enhance": _enhance,
    "lighten": _lighten,
    "print": _print,
    "grayscale": _grayscale,
    "bw": _black_white,
}


def processed_extension(filter_name: str) -> str:
    """Định dạng lưu ảnh đã xử lý: PNG cho ảnh nhị phân (nét chữ), JPEG cho còn lại."""
    return "png" if filter_name == "bw" else "jpg"


def apply_filter(image_bgr: np.ndarray, filter_name: str) -> np.ndarray:
    """Áp bộ lọc `filter_name` lên ảnh BGR đã làm phẳng, trả về ảnh BGR uint8."""
    if filter_name not in _IMPL:
        raise ValueError(f"Bộ lọc không hợp lệ: {filter_name!r}. Hỗ trợ: {', '.join(FILTERS)}")
    if image_bgr is None or image_bgr.size == 0:
        raise ValueError("Ảnh rỗng.")
    if image_bgr.dtype != np.uint8:
        image_bgr = np.clip(image_bgr, 0, 255).astype(np.uint8)
    if image_bgr.ndim == 2:
        image_bgr = cv2.cvtColor(image_bgr, cv2.COLOR_GRAY2BGR)
    out = _IMPL[filter_name](np.ascontiguousarray(image_bgr))
    return np.ascontiguousarray(out)
