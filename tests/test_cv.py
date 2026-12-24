"""Kiểm thử phần thị giác máy tính (không cần mạng, dùng ảnh tổng hợp)."""
from __future__ import annotations

import cv2
import numpy as np
import pytest

from app.cv import (
    FILTERS,
    apply_filter,
    detect_document_corners,
    is_convex_clockwise,
    order_points,
    polygon_area,
    rotate_corners,
    warp_document,
)


def make_desk(width=900, height=1200, seed=7):
    rng = np.random.default_rng(seed)
    base = np.zeros((height, width, 3), np.float32)
    base[:] = (52, 44, 38)  # nền gỗ tối (BGR)
    # vân gỗ + nhiễu
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    grain = 14 * np.sin(yy / 9.0 + xx / 40.0) + 8 * np.sin(xx / 17.0)
    base += grain[:, :, None]
    base += rng.normal(0, 6, base.shape)
    return np.clip(base, 0, 255).astype(np.uint8)


def make_page(width=560, height=760):
    page = np.full((height, width, 3), 244, np.uint8)
    page[:12, :] = 236
    page[-12:, :] = 236
    cv2.putText(page, "HOP DONG", (60, 110), cv2.FONT_HERSHEY_SIMPLEX, 1.4, (20, 20, 20), 3, cv2.LINE_AA)
    for i in range(14):
        y = 170 + i * 36
        cv2.line(page, (55, y), (width - 60 - (i % 4) * 40, y), (35, 35, 35), 3, cv2.LINE_AA)
    return page


def place_page(desk, page, angle_deg=8.0, scale=0.72, center=None):
    """Chép tờ giấy (đã xoay) lên mặt bàn, trả về ảnh và 4 góc thật (tl,tr,br,bl)."""
    h, w = page.shape[:2]
    sw, sh = int(w * scale), int(h * scale)
    page_small = cv2.resize(page, (sw, sh), interpolation=cv2.INTER_AREA)
    ph, pw = page_small.shape[:2]
    if center is None:
        center = (desk.shape[1] / 2.0, desk.shape[0] / 2.0)

    corners = np.array([[-pw / 2, -ph / 2], [pw / 2, -ph / 2], [pw / 2, ph / 2], [-pw / 2, ph / 2]], np.float32)
    a = np.deg2rad(angle_deg)
    rot = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]], np.float32)
    rotated = corners @ rot.T + np.array(center, np.float32)
    src = np.array([[0, 0], [pw - 1, 0], [pw - 1, ph - 1], [0, ph - 1]], np.float32)
    matrix = cv2.getPerspectiveTransform(src, rotated.astype(np.float32))
    warped = cv2.warpPerspective(page_small, matrix, (desk.shape[1], desk.shape[0]), flags=cv2.INTER_LINEAR)
    mask = cv2.warpPerspective(np.full((ph, pw), 255, np.uint8), matrix, (desk.shape[1], desk.shape[0]))
    out = desk.copy()
    out[mask > 127] = warped[mask > 127]
    # làm tối nhẹ góc ảnh cho giống ảnh chụp thật
    grad = np.linspace(1.0, 0.86, desk.shape[0], dtype=np.float32)[:, None, None]
    out = np.clip(out.astype(np.float32) * grad, 0, 255).astype(np.uint8)
    return out, order_points(rotated.astype(np.float32))


def corner_error(a, b):
    a = order_points(a)
    b = order_points(b)
    return float(np.mean(np.linalg.norm(a - b, axis=1)))


def test_order_points_and_convexity():
    pts = np.array([[300, 260], [40, 30], [20, 280], [310, 40]], np.float32)  # xáo trộn
    ordered = order_points(pts)
    assert ordered.tolist() == [[40.0, 30.0], [310.0, 40.0], [300.0, 260.0], [20.0, 280.0]]
    assert is_convex_clockwise(ordered)
    # đảo thứ tự → không còn thuận chiều kim đồng hồ
    assert not is_convex_clockwise(ordered[::-1])
    # tứ giác lõm
    concave = np.array([[0, 0], [100, 0], [40, 40], [0, 100]], np.float32)
    assert not is_convex_clockwise(concave)
    # diện tích hình vuông 100x100
    assert polygon_area([[0, 0], [100, 0], [100, 100], [0, 100]]) == pytest.approx(10000.0)


def test_detect_document_tilted_on_desk():
    desk = make_desk()
    page = make_page()
    img, true_corners = place_page(desk, page, angle_deg=7.0)
    assert corner_error(detect_document_corners(img), true_corners) < 14.0


def test_detect_document_negative_tilt():
    desk = make_desk(seed=11)
    img, true_corners = place_page(desk, make_page(), angle_deg=-12.0, scale=0.6)
    assert corner_error(detect_document_corners(img), true_corners) < 14.0


def test_detect_document_full_frame_page():
    page = make_page(800, 1100)
    corners = detect_document_corners(page)
    h, w = page.shape[:2]
    full = np.array([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]], np.float32)
    assert corner_error(corners, full) < 18.0


def test_detect_returns_valid_quad_even_without_document():
    rng = np.random.default_rng(3)
    noise = rng.integers(0, 255, (700, 900, 3), dtype=np.uint8)
    corners = detect_document_corners(noise)
    assert corners.shape == (4, 2)
    assert is_convex_clockwise(order_points(corners))


def test_warp_document_output_size_and_content():
    desk = make_desk()
    img, true_corners = place_page(desk, make_page(), angle_deg=6.0, scale=0.7)
    warped = warp_document(img, true_corners)
    # kích thước xấp xỉ kích thước tờ giấy đã thu nhỏ (560*0.7 x 760*0.7)
    assert abs(warped.shape[1] - 392) < 12
    assert abs(warped.shape[0] - 532) < 12
    # góc trên-trái của trang là giấy sáng, không phải mặt bàn tối
    patch = warped[40:80, 40:120].astype(np.float32)
    assert patch.mean() > 180
    with pytest.raises(ValueError):
        warp_document(img, [[0, 0], [1, 0], [1, 1], [0, 1]])


def test_rotate_corners_roundtrip():
    w, h = 400, 300
    pts = [[10, 20], [390, 30], [380, 290], [20, 280]]
    cw = rotate_corners(pts, w, h, True)
    back = rotate_corners(cw, h, w, False)
    assert np.allclose(order_points(back), order_points(pts), atol=1e-3)
    assert cw[:, 0].max() <= h - 1 + 1e-3
    assert cw[:, 1].max() <= w - 1 + 1e-3


def test_filters_output_and_ink_survival():
    desk = make_desk()
    img, true_corners = place_page(desk, make_page(), angle_deg=5.0)
    # tạo bóng đổ mạnh lên nửa trái ảnh
    h, w = img.shape[:2]
    ramp = np.linspace(0.45, 1.0, w, dtype=np.float32)[None, :, None]
    shadowed = np.clip(img.astype(np.float32) * ramp, 0, 255).astype(np.uint8)
    warped = warp_document(shadowed, true_corners)

    for name in FILTERS:
        out = apply_filter(warped, name)
        assert out.shape == warped.shape
        assert out.dtype == np.uint8
        assert out.mean() > 40  # không bị đen sạch

    # Magic Color: xoá bóng đổ → dải giấy phía trên (không có chữ) ở hai nửa trang đều trắng
    magic = apply_filter(warped, "magic_color")
    left_paper = magic[12:42, 15:140].mean()
    right_paper = magic[12:42, -140:-15].mean()
    assert left_paper > 240 and right_paper > 240
    assert abs(float(left_paper) - float(right_paper)) < 12
    # ảnh gốc bị bóng đổ rõ rệt → chứng tỏ bộ lọc đã thực sự khử bóng
    assert warped[12:42, 15:140].mean() < warped[12:42, -140:-15].mean() - 15

    # Đen trắng: chỉ gồm 0 và 255, nền trắng, có nét chữ đen
    bw = apply_filter(warped, "bw")
    assert set(np.unique(bw).tolist()) <= {0, 255}
    assert bw[15:40, 15:60].mean() > 200  # nền giấy trắng
    ink_ratio = float((bw[:, :, 0] == 0).mean())
    assert 0.01 < ink_ratio < 0.5

    with pytest.raises(ValueError):
        apply_filter(warped, "khong_ton_tai")


def test_lighten_and_print_filters():
    """Bộ lọc mới kiểu CamScanner: Làm sáng làm nền giấy sáng hơn, In sắc nét giữ nét đậm rõ."""
    assert {"lighten", "print"} <= set(FILTERS)
    desk = make_desk()
    img, true_corners = place_page(desk, make_page(), angle_deg=5.0)
    h, w = img.shape[:2]
    ramp = np.linspace(0.5, 1.0, w, dtype=np.float32)[None, :, None]
    shadowed = np.clip(img.astype(np.float32) * ramp, 0, 255).astype(np.uint8)
    warped = warp_document(shadowed, true_corners)

    light = apply_filter(warped, "lighten")
    assert light.shape == warped.shape and light.dtype == np.uint8
    assert light.mean() > warped.mean() + 5  # sáng hơn ảnh gốc
    # nền giấy hai bên đều trắng dù có bóng đổ
    assert light[12:42, 15:140].mean() > 235
    assert light[12:42, -140:-15].mean() > 235

    prt = apply_filter(warped, "print")
    assert prt.shape == warped.shape and prt.dtype == np.uint8
    assert prt.mean() > 150
    gray = cv2.cvtColor(prt, cv2.COLOR_BGR2GRAY).astype(np.float32)
    assert gray[12:42, 15:140].mean() > 240  # nền trắng sạch
    assert float((gray < 90).mean()) > 0.005  # vẫn còn nét chữ đậm
