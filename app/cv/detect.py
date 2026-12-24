"""Tự động phát hiện 4 góc tài liệu trong ảnh.

Chiến lược: tạo nhiều ứng viên tứ giác từ nhiều nguồn (Canny + morphology,
ngưỡng Otsu hai chiều, minAreaRect của contour lớn), sau đó chấm điểm từng ứng viên
bằng độ mạnh gradient dọc theo 4 cạnh + diện tích chiếm chỗ. Nếu không có ứng viên
đủ tin cậy, trả về toàn bộ khung ảnh (an toàn để người dùng tự kéo góc).
"""
from __future__ import annotations

import cv2
import numpy as np

from .geometry import is_convex_clockwise, order_points, polygon_area

DETECT_MAX_DIM = 1024
MIN_AREA_RATIO = 0.10  # tài liệu phải chiếm ít nhất 10% ảnh
MIN_SCORE = 0.42  # ngưỡng tin cậy để chấp nhận ứng viên


def _quad_score(quad: np.ndarray, grad: np.ndarray, sw: int, sh: int) -> float:
    """Điểm tin cậy của một tứ giác (đã sắp thứ tự) trong ảnh nhỏ sw x sh."""
    g = grad
    p95 = float(np.percentile(g, 95))
    if p95 < 1e-6:
        return 0.0
    g_norm = g / p95

    edge_scores: list[float] = []
    for i in range(4):
        p0 = quad[i]
        p1 = quad[(i + 1) % 4]
        vec = p1 - p0
        length = float(np.hypot(vec[0], vec[1]))
        if length < 1e-3:
            return 0.0
        # pháp tuyến đơn vị
        nx, ny = -vec[1] / length, vec[0] / length
        n = int(np.clip(length / 6.0, 14, 64))
        ts = np.linspace(0.05, 0.95, n)
        xs = p0[0] + vec[0] * ts
        ys = p0[1] + vec[1] * ts
        # bỏ mẫu sát biên ảnh (gradient biên không đáng tin)
        valid = (xs > 2) & (xs < sw - 3) & (ys > 2) & (ys < sh - 3)
        if valid.sum() < 4:
            continue
        xs, ys = xs[valid], ys[valid]
        best = np.zeros(xs.shape[0], dtype=np.float32)
        for off in (-1.5, -0.75, 0.0, 0.75, 1.5):
            sxp = np.clip(xs + nx * off, 0, sw - 1).astype(np.float32).reshape(1, -1)
            syp = np.clip(ys + ny * off, 0, sh - 1).astype(np.float32).reshape(1, -1)
            sampled = cv2.remap(g_norm, sxp, syp, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            best = np.maximum(best, sampled.ravel())
        edge_scores.append(float(np.clip(best, 0.0, 1.2).mean()))

    if len(edge_scores) < 3:
        return 0.0
    edge_support = float(np.mean(edge_scores))
    area_ratio = float(polygon_area(quad)) / float(sw * sh)
    return 0.65 * edge_support + 0.35 * area_ratio


def _candidates_from_mask(mask: np.ndarray, sw: int, sh: int) -> list[np.ndarray]:
    out: list[np.ndarray] = []
    contours, _ = cv2.findContours(mask, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return out
    contours = sorted(contours, key=cv2.contourArea, reverse=True)[:8]
    min_area = MIN_AREA_RATIO * sw * sh * 0.6
    for c in contours:
        area = cv2.contourArea(c)
        if area < min_area:
            continue
        peri = cv2.arcLength(c, True)
        for eps in (0.012, 0.02, 0.03, 0.045, 0.06):
            approx = cv2.approxPolyDP(c, eps * peri, True)
            if len(approx) == 4 and cv2.isContourConvex(approx):
                out.append(approx.reshape(4, 2).astype(np.float32))
                break
        rect = cv2.minAreaRect(c)
        if rect[1][0] > 1 and rect[1][1] > 1:
            out.append(cv2.boxPoints(rect).astype(np.float32))
    return out


def detect_document_corners(image_bgr: np.ndarray) -> np.ndarray:
    """Trả về 4 góc tài liệu (toạ độ pixel ảnh gốc) theo thứ tự tl, tr, br, bl."""
    if image_bgr is None or image_bgr.ndim != 3:
        raise ValueError("Ảnh đầu vào không hợp lệ.")
    h, w = image_bgr.shape[:2]
    full = np.array([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]], dtype=np.float32)
    if min(h, w) < 64:
        return full

    scale = min(1.0, DETECT_MAX_DIM / float(max(h, w)))
    if scale < 1.0:
        small = cv2.resize(
            image_bgr,
            (max(1, int(round(w * scale))), max(1, int(round(h * scale)))),
            interpolation=cv2.INTER_AREA,
        )
    else:
        small = image_bgr
    sh, sw = small.shape[:2]

    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (5, 5), 0)

    # Gradient magnitude cho việc chấm điểm cạnh
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    grad = cv2.magnitude(gx, gy)

    raw: list[np.ndarray] = []

    # 1) Canny với ngưỡng thích nghi theo median, đóng nhiều mức
    median = float(np.median(gray))
    low = int(max(0, 0.66 * median))
    high = int(min(255, max(low + 25, 1.33 * median)))
    edges = cv2.Canny(gray, low, high)
    for close_k in (3, 5, 9):
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (close_k, close_k))
        closed = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel, iterations=2)
        raw.extend(_candidates_from_mask(closed, sw, sh))

    # 2) Canny với ngưỡng cố định rộng rãi (ảnh tương phản thấp)
    edges2 = cv2.Canny(gray, 15, 60)
    closed2 = cv2.morphologyEx(edges2, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8), iterations=2)
    raw.extend(_candidates_from_mask(closed2, sw, sh))

    # 3) Ngưỡng Otsu hai chiều (giấy sáng trên nền tối, hoặc ngược lại)
    _, otsu = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    k7 = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
    for mask in (otsu, 255 - otsu):
        m = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, k7, iterations=2)
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8), iterations=1)
        raw.extend(_candidates_from_mask(m, sw, sh))

    best_quad: np.ndarray | None = None
    best_score = 0.0
    min_side = 0.08 * min(sw, sh)

    for cand in raw:
        quad = order_points(cand)
        # kẹp trong khung ảnh
        quad[:, 0] = np.clip(quad[:, 0], 0, sw - 1)
        quad[:, 1] = np.clip(quad[:, 1], 0, sh - 1)
        quad = order_points(quad)
        if not is_convex_clockwise(quad):
            continue
        area = polygon_area(quad)
        if area < MIN_AREA_RATIO * sw * sh:
            continue
        sides = [float(np.linalg.norm(quad[(i + 1) % 4] - quad[i])) for i in range(4)]
        if min(sides) < min_side:
            continue
        score = _quad_score(quad, grad, sw, sh)
        if score > best_score:
            best_score = score
            best_quad = quad

    if best_quad is None or best_score < MIN_SCORE:
        return full

    corners = best_quad / float(scale)
    corners[:, 0] = np.clip(corners[:, 0], 0, w - 1)
    corners[:, 1] = np.clip(corners[:, 1], 0, h - 1)
    return order_points(corners)
