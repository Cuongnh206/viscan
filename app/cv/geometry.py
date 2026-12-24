"""Hình học cho pipeline scan: sắp xếp góc, kiểm tra tứ giác, biến đổi phối cảnh."""
from __future__ import annotations

import cv2
import numpy as np

# Giới hạn kích thước ảnh sau khi làm phẳng (tránh ngốn RAM với ảnh siêu lớn)
MAX_OUTPUT_PIXELS = 64_000_000
MIN_OUTPUT_SIDE = 16


def _cross(o, a, b) -> float:
    return float((a[0] - o[0]) * (b[1] - a[1]) - (a[1] - o[1]) * (b[0] - a[0]))


def _signed_area2(pts: np.ndarray) -> float:
    """2 lần diện tích có dấu (dương = thuận chiều kim đồng hồ trên màn hình)."""
    x = pts[:, 0]
    y = pts[:, 1]
    return float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def polygon_area(pts) -> float:
    """Diện tích tứ giác (không dấu)."""
    arr = np.asarray(pts, dtype=np.float32).reshape(-1, 2)
    if arr.shape[0] < 3:
        return 0.0
    return abs(_signed_area2(arr)) / 2.0


def order_points(pts) -> np.ndarray:
    """Sắp 4 điểm theo thứ tự [trên-trái, trên-phải, dưới-phải, dưới-trái].

    Dùng phương pháp tổng/hiệu toạ độ (ổn định với tài liệu nghiêng trong ±45°).
    Nếu các điểm bị trùng (tứ giác thoái hoá) thì sắp theo góc quanh tâm.
    """
    arr = np.asarray(pts, dtype=np.float32).reshape(-1, 2)
    if arr.shape[0] != 4:
        raise ValueError("Cần đúng 4 điểm.")
    if not np.all(np.isfinite(arr)):
        raise ValueError("Toạ độ điểm không hợp lệ.")

    s = arr.sum(axis=1)
    d = arr[:, 1] - arr[:, 0]
    tl = arr[int(np.argmin(s))]
    br = arr[int(np.argmax(s))]
    tr = arr[int(np.argmin(d))]
    bl = arr[int(np.argmax(d))]
    ordered = np.array([tl, tr, br, bl], dtype=np.float32)

    uniq = {(float(p[0]), float(p[1])) for p in ordered}
    if len(uniq) < 4:
        center = arr.mean(axis=0)
        angles = np.arctan2(arr[:, 1] - center[1], arr[:, 0] - center[0])
        ordered = arr[np.argsort(angles)].astype(np.float32)
        if _signed_area2(ordered) < 0:
            ordered = ordered[::-1].copy()
    return np.ascontiguousarray(ordered)


def is_convex_clockwise(pts) -> bool:
    """True nếu 4 điểm (đã sắp thứ tự) tạo thành tứ giác lồi thuận chiều kim đồng hồ."""
    arr = np.asarray(pts, dtype=np.float32).reshape(-1, 2)
    if arr.shape[0] != 4:
        return False
    for i in range(4):
        a, b, c = arr[i], arr[(i + 1) % 4], arr[(i + 2) % 4]
        if _cross(a, b, c) <= 1e-4:
            return False
    return True


def rotate_corners(corners, width: int, height: int, clockwise: bool = True) -> np.ndarray:
    """Cập nhật toạ độ 4 góc khi xoay ảnh 90° (width/height là kích thước ảnh TRƯỚC khi xoay)."""
    pts = np.asarray(corners, dtype=np.float32).reshape(4, 2)
    if clockwise:
        # (x, y) -> (H - 1 - y, x)
        out = np.stack([height - 1 - pts[:, 1], pts[:, 0]], axis=1)
    else:
        # (x, y) -> (y, W - 1 - x)
        out = np.stack([pts[:, 1], width - 1 - pts[:, 0]], axis=1)
    return order_points(out)


def warp_document(image: np.ndarray, corners, max_output_pixels: int = MAX_OUTPUT_PIXELS) -> np.ndarray:
    """Cắt & làm phẳng tài liệu theo 4 góc (perspective transform)."""
    if image is None or image.size == 0:
        raise ValueError("Ảnh rỗng.")
    pts = order_points(corners)
    tl, tr, br, bl = pts
    width = max(float(np.linalg.norm(tr - tl)), float(np.linalg.norm(br - bl)))
    height = max(float(np.linalg.norm(bl - tl)), float(np.linalg.norm(br - tr)))

    scale = 1.0
    pixels = width * height
    if pixels > max_output_pixels:
        scale = float(np.sqrt(max_output_pixels / pixels))
    out_w = int(round(width * scale))
    out_h = int(round(height * scale))
    if out_w < MIN_OUTPUT_SIDE or out_h < MIN_OUTPUT_SIDE:
        raise ValueError("Vùng chọn quá nhỏ để làm phẳng.")

    dst = np.array(
        [[0, 0], [out_w - 1, 0], [out_w - 1, out_h - 1], [0, out_h - 1]],
        dtype=np.float32,
    )
    matrix = cv2.getPerspectiveTransform(pts, dst)
    return cv2.warpPerspective(
        image,
        matrix,
        (out_w, out_h),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE,
    )
