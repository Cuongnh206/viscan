# ViScan — Ứng dụng scan tài liệu

Web app scan tài liệu (kiểu CamScanner) viết bằng Python, chạy local trên máy của bạn, dùng tốt trên cả máy tính và điện thoại.

**Chạy thử ngay:**

| Cách | Lệnh / thao tác | Ghi chú |
|---|---|---|
| Windows (nhanh nhất) | nháy đúp `start.bat` | tự cài thư viện lần đầu rồi mở trình duyệt |
| Mọi hệ điều hành | `python -m pip install -r requirements.txt` rồi `python run.py` | cần Python 3.10+ |
| GitHub Codespaces | **Code → Codespaces → Create codespace on main** | tự cài thư viện, tự chạy server và mở sẵn tab preview cổng 8000 |
| Docker | `docker build -t viscan .` rồi `docker run -p 8000:8000 -v viscan-data:/data viscan` | dữ liệu lưu trong volume `/data` |
| Render (công khai) | bấm **Deploy to Render** ở mục 1 bên dưới | có link https cho người khác vào thử; chi tiết và lưu ý ở bên dưới |

**Tính năng hiện có (MVP):**

- Thêm trang bằng cách **chụp ảnh** hoặc **chọn ảnh** (một hoặc nhiều ảnh cùng lúc), hỗ trợ JPG, PNG, WEBP, HEIC (iPhone).
- **Tự động phát hiện 4 góc** tài liệu trên nền phức tạp, tự cắt và làm phẳng phối cảnh.
- **Chỉnh góc thủ công**: kéo 4 nút góc hoặc kéo cả vùng chọn, có kính lúp phóng to, lưới chia 3, chặn góc tự cắt nhau.
- **5 bộ lọc làm sạch ảnh**: Gốc, Magic Color (khử bóng đổ + cân trắng + tăng tương phản), Tăng cường, Xám, Đen trắng.
- **Xoay trái/phải**, **sắp xếp thứ tự trang**, **xóa trang**, đổi tên tài liệu.
- Quản lý nhiều tài liệu trong thư viện (ảnh thu nhỏ, số trang, thời gian cập nhật).
- **Mỗi khách một thư viện riêng**: trình duyệt/thiết bị được cấp mã khách ẩn danh bằng cookie; chỉ thấy và thao tác được tài liệu của mình, người khác mở link tài liệu/ảnh của bạn sẽ nhận 404 (chi tiết & lưu ý ở mục Render).
- **Xuất PDF khổ A4** (tự xoay ngang cho trang ngang), có bookmark từng trang và tiêu đề tài liệu.
- Dữ liệu lưu ngay trên máy (SQLite + file ảnh trong thư mục `data/`), không cần Internet.

## 1. Cài đặt & chạy local

Yêu cầu: **Python 3.10+** (đã kiểm thử với Python 3.12 trên Windows).

**Windows:** nháy đúp `start.bat` (hoặc chạy trong PowerShell):

```powershell
.\start.bat
```

**Thủ công (mọi hệ điều hành):**

```powershell
python -m pip install -r requirements.txt
python run.py
```

Trình duyệt sẽ tự mở tại `http://127.0.0.1:8000`.

Tùy chọn khi chạy:

```powershell
python run.py --port 8080        # đổi cổng
python run.py --lan              # cho điện thoại cùng Wi-Fi truy cập: http://<IP-máy-tính>:8000
python run.py --no-browser       # không tự mở trình duyệt
```

> Khi dùng `--lan`: mở firewall cho cổng đang dùng (lần đầu Windows sẽ hỏi). Ứng dụng chưa có đăng nhập — chỉ dùng trong mạng tin cậy, không mở ra Internet.

**Chạy trên GitHub Codespaces (không cần cài gì trên máy):** mở `https://codespaces.new/<tài-khoản>/viscan` → bấm **Create codespace on main**. Cấu hình `.devcontainer/devcontainer.json` sẽ tự cài thư viện, chạy server cổng 8000 (script `scripts/codespaces-start.sh`) và mở tab preview **ViScan**. Lần đầu mất khoảng 1–3 phút để cài thư viện. Dữ liệu trong Codespaces chỉ là tạm thời.

> Nếu tab preview bị trắng hoặc báo chưa kết nối được: đợi vài giây rồi bấm **Reload** trong tab preview (hoặc mở tab **Ports** ở panel dưới, bấm biểu tượng quả địa cầu ở cổng `8000`). Vẫn lỗi thì mở **Terminal** trong Codespace và chạy:
>
> ```bash
> git pull
> bash scripts/codespaces-start.sh
> cat /tmp/viscan.log
> ```
>
> Nếu bạn đã tạo Codespace từ trước khi có bản cập nhật này, hãy xoá Codespace cũ tại https://github.com/codespaces rồi tạo lại từ link trên (hoặc chạy lệnh `git pull && bash scripts/codespaces-start.sh` ở trên).

**Chạy bằng Docker:**

```powershell
docker build -t viscan .
docker run --rm -p 8000:8000 -v viscan-data:/data viscan
```

Mở `http://127.0.0.1:8000`. Ảnh/tài liệu được lưu trong volume `viscan-data`. Container lắng nghe `0.0.0.0:${PORT:-8000}` nên dùng được với mọi nền tảng hosting (Render, Railway, Cloud Run, VPS...). Health check: `/api/health`.

**Chạy công khai để người khác trải nghiệm (Render — miễn phí):**

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/Cuongnh206/viscan)

1. Bấm nút **Deploy to Render** ở trên (hoặc vào https://dashboard.render.com → **New +** → **Blueprint**).
2. Đăng nhập / đăng ký Render bằng tài khoản GitHub (miễn phí, không cần thẻ).
3. Chọn repo `Cuongnh206/viscan` → Render đọc file `render.yaml` → bấm **Apply** / **Deploy Blueprint**.
4. Chờ 3–6 phút để Render build Docker image lần đầu. Xong, Render cấp link dạng `https://viscan-xxxx.onrender.com` (hiện ở đầu trang service) — gửi link này cho người khác là dùng được ngay trên điện thoại hoặc máy tính.

Lưu ý về gói **Free** của Render (đã cấu hình sẵn trong `render.yaml`):

- Trang **tự ngủ sau 15 phút** không có người truy cập; khách vào lần đầu sẽ thấy trang chờ ~30–60 giây để "đánh thức" rồi app tự tải.
- Ổ đĩa là **tạm thời**: tài liệu đã scan sẽ mất khi service ngủ / khởi động lại / deploy mới. Phù hợp để trải nghiệm thử, không dùng lưu trữ lâu dài.
- Máy free chỉ có **0.1 CPU / 512 MB RAM**: `render.yaml` đặt sẵn `VISCAN_MAX_SIDE=2200` (ảnh được thu nhỏ còn cạnh dài 2200 px) cho vừa RAM; mỗi trang có thể mất vài giây đến ~15 giây. Khi chạy local, ảnh mặc định được giữ tới 3200 px.
- **Mỗi khách một thư viện riêng (không cần đăng nhập)**: mỗi trình duyệt/thiết bị được cấp một mã khách ẩn danh (cookie `HttpOnly`); tài liệu, ảnh và file media của ai người đó chỉ thấy (người khác truy cập link tài liệu/file của bạn sẽ nhận 404). Không dùng chung dữ liệu giữa các khách. Hệ quả: xoá cookie / đổi trình duyệt / dùng ẩn danh sẽ vào thư viện mới; bản cập nhật này tự nâng cấp DB cũ và giao các tài liệu còn sót (chưa có chủ) cho khách đầu tiên mở app sau khi cập nhật. Muốn đăng nhập thật bằng tài khoản hoặc chia sẻ chung một thư viện thì cần làm thêm.
- Sau này chỉ cần `git push` lên `main` là Render tự deploy lại.

Chạy test:

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
```

## 2. Cách sử dụng

1. Bấm **Quét tài liệu mới** → chọn **Chụp ảnh** hoặc **Chọn từ thiết bị**.
2. Ảnh được tải lên, hệ thống tự tìm 4 góc và làm phẳng; màn hình mở chế độ **Chỉnh góc**:
   - Kéo 4 nút tròn để khớp mép giấy (có kính lúp), hoặc kéo bên trong vùng chọn để di chuyển cả khung.
   - Chọn bộ lọc ở thanh bên dưới (áp dụng khi bấm **Áp dụng**).
   - Bấm **Áp dụng** để cắt & làm phẳng, hoặc **Hủy** để giữ kết quả tự động.
3. Sau khi áp dụng: đổi bộ lọc trực tiếp, **Xoay trái/phải**, **Ra trước/Ra sau**, **Xóa trang**, **Chỉnh góc** lại.
4. Bấm **＋ Thêm trang** để thêm trang (chọn nhiều ảnh cùng lúc để xử lý hàng loạt).
5. Bấm **Xuất PDF** để tải file PDF về máy. Bấm nút quay lại để về thư viện tài liệu.

## 3. Cấu trúc dự án

```
app/
  main.py            FastAPI: REST API + phục vụ giao diện
  services.py        Nghiệp vụ: tạo trang, xử lý ảnh, xoay/chuyển/xóa, xuất PDF
  repository.py      Truy cập SQLite (documents, pages)
  config.py          Đường dẫn data/, giới hạn upload/kích thước ảnh
  cv/
    geometry.py      Sắp xếp 4 góc, kiểm tra tứ giác lồi, warp phối cảnh, xoay góc
    detect.py        Tự động phát hiện 4 góc tài liệu (nhiều chiến lược + chấm điểm cạnh)
    enhance.py       Các bộ lọc làm sạch ảnh (magic_color, enhance, grayscale, bw)
  static/
    index.html, styles.css, app.js, favicon.svg
data/                (tự tạo khi chạy) viscan.db, originals/, pages/, exports/
tests/
  test_cv.py         Test thuật toán thị giác với ảnh tổng hợp
  test_api.py        Test API end-to-end (upload → xử lý → xoay → PDF → xóa)
run.py               Trình khởi chạy (python run.py)
start.bat            Chạy nhanh trên Windows (tự cài thư viện nếu thiếu)
Dockerfile           Đóng gói chạy bằng Docker
render.yaml          Cấu hình deploy công khai lên Render (Blueprint, gói Free)
.devcontainer/       Cấu hình GitHub Codespaces (chạy thử ngay trên GitHub)
scripts/             Script khởi động server cho Codespaces (codespaces-start.sh)
.github/workflows/   CI: tự chạy pytest khi push
```

## 4. Kiến trúc & luồng dữ liệu

```
Trình duyệt (canvas: kéo góc, kính lúp, thumbnail)
   │  multipart ảnh gốc                │ JSON {corners, filter}
   ▼                                   ▼
FastAPI ──► services.create_page ──► cv.detect_document_corners (tìm 4 góc)
        ──► cv.geometry.warp_document (biến đổi phối cảnh)
        ──► cv.enhance.apply_filter (làm sạch ảnh)
        ──► lưu originals/<id>.jpg , pages/<id>.jpg|png ; SQLite viscan.db
        ──► xuất PDF: PyMuPDF ghép các trang đã xử lý thành A4
```

- **Ảnh gốc** luôn được giữ lại → chỉnh góc/lọc/xoay nhiều lần không làm giảm chất lượng tích luỹ (trừ mỗi lần xoay có mã hoá lại JPEG chất lượng 95).
- **Tác vụ nặng** (giải mã ảnh, phát hiện góc, warp, lọc, xuất PDF) chạy trong threadpool để không chặn vòng lặp sự kiện.
- **Cache**: file media có URL kèm `?v=<phiên bản>` nên trình duyệt cache lâu dài; mỗi lần xử lý lại sinh phiên bản mới.

### Thuật toán chính

- **Phát hiện góc** (`app/cv/detect.py`): tạo ứng viên tứ giác từ (1) Canny với ngưỡng thích nghi theo median + đóng morphology nhiều mức, (2) Canny ngưỡng thấp, (3) ngưỡng Otsu hai chiều, (4) `minAreaRect` của các contour lớn. Mỗi ứng viên được chấm điểm bằng **độ mạnh gradient dọc theo 4 cạnh** (lấy mẫu dày đặc, chịu được lệch ±1.5px) và **tỉ lệ diện tích**. Nếu không có ứng viên đủ tin cậy → trả về toàn bộ khung ảnh để người dùng tự kéo góc.
- **Làm phẳng** (`geometry.py`): sắp góc tl/tr/br/bl bằng tổng–hiệu toạ độ, tính kích thước đích từ độ dài các cạnh đối diện, `getPerspectiveTransform` + `warpPerspective`, giới hạn 64MP.
- **Magic Color**: ước lượng nền chiếu sáng ở độ phân giải thấp (morphological closing + blur) → chia ảnh cho nền để khử bóng đổ → cân trắng gray-world có kiểm soát → giãn tương phản theo percentile độ sáng → tăng bão hoà → unsharp mask.
- **Đen trắng**: sau khử bóng đổ → giãn tương phản → Gaussian + median blur → ngưỡng Otsu cộng thêm biên độ nhỏ để giữ nét mảnh.

## 5. API tóm tắt

| Method | Đường dẫn | Chức năng |
|---|---|---|
| GET | `/api/documents` | Danh sách tài liệu (kèm `page_count`, `thumbnail_url`) |
| POST | `/api/documents` | Tạo tài liệu mới `{title?}` |
| GET | `/api/documents/{id}` | Chi tiết tài liệu + danh sách trang |
| PATCH | `/api/documents/{id}` | Đổi tên `{title}` |
| DELETE | `/api/documents/{id}` | Xóa tài liệu và toàn bộ file |
| POST | `/api/documents/{id}/pages` | Upload ảnh (multipart `file`) → tự cắt góc, làm phẳng, lọc mặc định |
| GET | `/api/documents/{id}/export.pdf` | Xuất PDF |
| GET | `/api/pages/{id}` | Thông tin một trang |
| POST | `/api/pages/{id}/process` | `{corners?: [[x,y]×4], filter?}` → cắt lại / đổi bộ lọc |
| POST | `/api/pages/{id}/rotate` | `{direction: "cw" \| "ccw"}` |
| POST | `/api/pages/{id}/move` | `{direction: "left" \| "right"}` |
| DELETE | `/api/pages/{id}` | Xóa trang |
| GET | `/api/filters`, `/api/health` | Danh sách bộ lọc, kiểm tra tình trạng |
| GET | `/` , `/media/{originals\|pages}/{file}` | Giao diện, file ảnh |

Tài liệu API tương tác: mở `http://127.0.0.1:8000/docs` khi đang chạy.

## 6. Giới hạn hiện tại & lộ trình gợi ý

Đây là bản MVP (scan + PDF cơ bản). Các phần trong dàn ý ban đầu chưa làm:

- **OCR & Document AI**: OCR tiếng Việt/Anh, PDF có lớp text tìm kiếm, xuất Word/Excel, trích xuất hóa đơn/CCCD.
- **Dewarp trang cong** (sách gáy dày), khử lóa/glare, khử bleed-through, chống nhiễu moiré.
- **Chụp thông minh thời gian thực** (tự chụp khi lật trang), quét trực tiếp bằng camera trong app (hiện dùng camera hệ thống qua ô chọn file).
- **Tài khoản, đồng bộ đám mây, tìm kiếm toàn văn, mã hóa PDF/mật khẩu, watermark, ký số**.
- **Backend quy mô lớn**: object storage, message queue, GPU/autoscaling, CDN.
- **Tuân thủ**: ISO/IEC 27001/27701, GDPR/Nghị định 13/2023 — cần bổ sung khi đưa lên dịch vụ trực tuyến.
- **Monetization**: freemium/paywall, quảng cáo, thống kê chất lượng (tỉ lệ auto-crop đúng, CER/WER, p95).

Thứ tự gợi ý tiếp theo: (1) OCR tiếng Việt + PDF tìm kiếm được → (2) nâng cấp detect/warp (dewarp, khử lóa) → (3) đóng gói mobile (Capacitor/Flutter + backend) → (4) tài khoản, đồng bộ, bảo mật.

## 7. Ghi chú kỹ thuật

- Thư mục dữ liệu mặc định là `./data`; đổi bằng biến môi trường `VISCAN_DATA_DIR`.
- Giới hạn upload 40MB/ảnh, ảnh tối đa ~120 megapixel.
- Ảnh được lưu theo chuẩn hoá: tự xoay theo EXIF, PNG trong suốt đổ nền trắng, lưu JPEG chất lượng 95.
- Xoá trang/tài liệu sẽ xoá luôn file ảnh liên quan trên đĩa.
- Giao diện tiếng Việt, tối ưu cảm ứng (con trỏ pointer events, kính lúp, vùng chạm lớn).
