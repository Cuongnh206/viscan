# ViScan — Ứng dụng scan tài liệu

Web app scan tài liệu (kiểu CamScanner) viết bằng Python, chạy local trên máy của bạn, dùng tốt trên cả máy tính và điện thoại. Phiên bản **0.2.0** nâng cấp giao diện & tính năng theo hướng CamScanner.

**Chạy thử ngay:**

| Cách | Lệnh / thao tác | Ghi chú |
|---|---|---|
| Windows (nhanh nhất) | nháy đúp `start.bat` | tự cài thư viện lần đầu rồi mở trình duyệt |
| Mọi hệ điều hành | `python -m pip install -r requirements.txt` rồi `python run.py` | cần Python 3.10+ |
| GitHub Codespaces | **Code → Codespaces → Create codespace on main** | tự cài thư viện, tự chạy server và mở sẵn tab preview cổng 8000 |
| Docker | `docker build -t viscan .` rồi `docker run -p 8000:8000 -v viscan-data:/data viscan` | dữ liệu lưu trong volume `/data`, **có sẵn OCR tiếng Việt/Anh** |
| Render (công khai) | bấm **Deploy to Render** ở mục 1 bên dưới | có link https cho người khác vào thử; chi tiết và lưu ý ở bên dưới |

**Tính năng hiện có:**

- **Trang chủ kiểu CamScanner**: thanh tìm kiếm (tên tài liệu **và chữ OCR** bên trong trang), sắp xếp (Mới cập nhật / Mới tạo / Tên A→Z / Nhiều trang), thao tác nhanh **Chụp tài liệu**, **Nhập ảnh**, **Ghép CCCD-CMND**, lưới tài liệu có ảnh thu nhỏ, số trang, nhãn OCR.
- **Máy ảnh trong app (theo kiểu CamScanner)**: mở camera trực tiếp (`getUserMedia`), khung ngắm A4 + đường quét, chụp liên tiếp nhiều trang (dải ảnh vừa chụp), đèn pin (nếu máy hỗ trợ), nút **Xong** để tạo tài liệu một lần. Trình duyệt không mở được camera (bị chặn quyền, không có thiết bị, không phản hồi) sẽ tự hiện thẻ gợi ý dùng camera hệ thống / chọn ảnh có sẵn.
- **Nhập ảnh** một hoặc nhiều ảnh cùng lúc, hỗ trợ JPG, PNG, WEBP, HEIC (iPhone).
- **Tự động phát hiện 4 góc** tài liệu trên nền phức tạp, tự cắt và làm phẳng phối cảnh.
- **Chỉnh góc thủ công**: kéo 4 nút góc hoặc kéo cả vùng chọn, có kính lúp phóng to, lưới chia 3, chặn góc tự cắt nhau.
- **7 bộ lọc làm sạch ảnh** (xem trước ngay trên băng chuyền ảnh thu nhỏ): Gốc, **Magic Color** (mặc định — khử bóng đổ + cân trắng + tăng tương phản), Tăng cường, **Làm sáng**, **In sắc nét**, Xám, Đen trắng. Nút **Áp dụng cho tất cả trang** đổi bộ lọc cho cả tài liệu một lần.
- **Sắp xếp trang bằng kéo–thả** ảnh thu nhỏ (trên điện thoại: giữ lâu rồi kéo), hoặc nút **Ra trước / Ra sau**; **Xoay trái/phải**, **Xóa trang**, đổi tên tài liệu ngay trên thanh tiêu đề.
- **OCR tiếng Việt + Anh** (Tesseract, tuỳ chọn): nhận dạng chữ từng trang hoặc cả tài liệu, xem / sao chép văn bản, tìm tài liệu theo nội dung chữ. Khi máy chưa cài Tesseract, app vẫn hoạt động bình thường và báo rõ cách cài; chữ OCR tự xóa khi cắt góc/xoay làm thay đổi hình học trang.
- **Ghép CCCD/CMND 2 mặt trên 1 trang A4**: tải mặt trước + mặt sau, tự phát hiện & làm phẳng từng thẻ, bo góc + đổ bóng, ghép cân đối giữa trang A4 trắng.
- **Xuất PDF nâng cao**: chọn chất lượng (Nhỏ gọn / Cân bằng / Chất lượng cao), **đặt mật khẩu** (mã hoá AES-256), **đóng dấu watermark** chéo (font Noto Sans hỗ trợ tiếng Việt), **PDF tìm kiếm / copy được chữ** (lớp text ẩn từ OCR), bookmark từng trang. **Khổ giấy tự động theo tỉ lệ trang** (A4 dọc/ngang, Letter, Legal hoặc khổ đúng theo nội dung) — không cần người dùng chỉnh.
- **Xuất ảnh ZIP** (tất cả trang JPEG + tuỳ chọn `van-ban-ocr.txt`) và **ảnh dài JPG** (ghép dọc các trang).
- **Mỗi khách một thư viện riêng**: trình duyệt/thiết bị được cấp mã khách ẩn danh bằng cookie; chỉ thấy và thao tác được tài liệu của mình, người khác mở link tài liệu/ảnh của bạn sẽ nhận 404 (chi tiết & lưu ý ở mục Render).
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

> Khi dùng `--lan`: mở firewall cho cổng đang dùng (lần đầu Windows sẽ hỏi). Ứng dụng chưa có đăng nhập — chỉ dùng trong mạng tin cậy, không mở ra Internet. Camera trực tiếp trong app cần **HTTPS hoặc localhost** (nếu mở qua IP LAN bằng http, app tự chuyển sang thẻ gợi ý dùng camera hệ thống).

**Bật OCR khi chạy local (tuỳ chọn):** OCR dùng [Tesseract](https://github.com/tesseract-ocr/tesseract) + gói tiếng Việt. Cài Tesseract rồi khởi động lại app:

- Windows: cài bản cài đặt Tesseract (chọn thêm gói *Vietnamese*), thêm thư mục cài vào `PATH`.
- Ubuntu/Debian: `sudo apt-get install tesseract-ocr tesseract-ocr-vie tesseract-ocr-eng`
- macOS (Homebrew): `brew install tesseract tesseract-lang`
- Kiểm tra: `tesseract --version` và mở `http://127.0.0.1:8000/api/ocr/status` (hoặc bấm **Nhận dạng chữ** trong app).

Không cài Tesseract thì mọi tính năng khác vẫn chạy bình thường; riêng OCR báo “chưa được cài trên máy chủ này”. Có thể đổi ngôn ngữ OCR bằng biến môi trường `VISCAN_OCR_LANG` (mặc định `vie+eng`). **Chạy bằng Docker thì không cần cài gì thêm** — image đã cài sẵn Tesseract + gói tiếng Việt/Anh.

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

Mở `http://127.0.0.1:8000`. Ảnh/tài liệu được lưu trong volume `viscan-data`. Image cài sẵn Tesseract (tiếng Việt + Anh). Container lắng nghe `0.0.0.0:${PORT:-8000}` nên dùng được với mọi nền tảng hosting (Render, Railway, Cloud Run, VPS...). Health check: `/api/health`.

**Chạy công khai để người khác trải nghiệm (Render — miễn phí):**

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/Cuongnh206/viscan)

1. Bấm nút **Deploy to Render** ở trên (hoặc vào https://dashboard.render.com → **New +** → **Blueprint**).
2. Đăng nhập / đăng ký Render bằng tài khoản GitHub (miễn phí, không cần thẻ).
3. Chọn repo `Cuongnh206/viscan` → Render đọc file `render.yaml` → bấm **Apply** / **Deploy Blueprint**.
4. Chờ 4–8 phút để Render build Docker image lần đầu (bản 0.2 cài thêm Tesseract + gói tiếng Việt). Xong, Render cấp link dạng `https://viscan-xxxx.onrender.com` (hiện ở đầu trang service) — gửi link này cho người khác là dùng được ngay trên điện thoại hoặc máy tính.

> **Đã deploy từ bản trước?** Sau khi `git push` bản 0.2 lên `main`, Render sẽ tự build lại bằng Dockerfile mới (có Tesseract). Nên vào Render → service → **Manual Deploy → Clear build cache & deploy** để chắc chắn image được build lại.

Lưu ý về gói **Free** của Render (đã cấu hình sẵn trong `render.yaml`):

- Trang **tự ngủ sau 15 phút** không có người truy cập; khách vào lần đầu sẽ thấy trang chờ ~30–60 giây để "đánh thức" rồi app tự tải.
- Ổ đĩa là **tạm thời**: tài liệu đã scan sẽ mất khi service ngủ / khởi động lại / deploy mới. Phù hợp để trải nghiệm thử, không dùng lưu trữ lâu dài.
- Máy free chỉ có **0.1 CPU / 512 MB RAM**: `render.yaml` đặt sẵn `VISCAN_MAX_SIDE=2200` (ảnh được thu nhỏ còn cạnh dài 2200 px) cho vừa RAM; mỗi trang có thể mất vài giây đến ~15 giây, **OCR một trang có thể mất 5–20 giây** trên CPU free. Khi chạy local, ảnh mặc định được giữ tới 3200 px.
- **Mỗi khách một thư viện riêng (không cần đăng nhập)**: mỗi trình duyệt/thiết bị được cấp một mã khách ẩn danh (cookie `HttpOnly`); tài liệu, ảnh và file media của ai người đó chỉ thấy (người khác truy cập link tài liệu/file của bạn sẽ nhận 404). Không dùng chung dữ liệu giữa các khách. Hệ quả: xoá cookie / đổi trình duyệt / dùng ẩn danh sẽ vào thư viện mới; bản cập nhật này tự nâng cấp DB cũ và giao các tài liệu còn sót (chưa có chủ) cho khách đầu tiên mở app sau khi cập nhật. Muốn đăng nhập thật bằng tài khoản hoặc chia sẻ chung một thư viện thì cần làm thêm.
- Sau này chỉ cần `git push` lên `main` là Render tự deploy lại.

Chạy test:

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
```

## 2. Cách sử dụng

1. Ở trang chủ, chọn một trong các thao tác nhanh:
   - **Chụp tài liệu**: đưa tài liệu vào khung A4, bấm nút chụp (có thể chụp nhiều trang liên tiếp), bấm **Xong** để tạo tài liệu. Nếu trình duyệt không mở được camera, dùng nút trong thẻ gợi ý (mở camera hệ thống / chọn ảnh có sẵn).
   - **Nhập ảnh**: chọn một hoặc nhiều ảnh cùng lúc.
   - **Ghép CCCD / CMND**: chọn ảnh mặt trước + mặt sau → **Ghép thành trang A4**.
2. Màn hình soạn tài liệu mở ra:
   - Băng chuyền bộ lọc bên dưới: bấm để xem trước & áp dụng ngay (Gốc, Magic Color, Tăng cường, Làm sáng, In sắc nét, Xám, Đen trắng). Nút **Áp dụng cho tất cả trang** trên thanh công cụ để đổi cả tài liệu.
   - Băng chuyền trang: bấm để chọn trang, **giữ & kéo** để đổi thứ tự, nút **＋ Thêm trang** để thêm ảnh/ghép CCCD.
   - Thanh công cụ: **Chỉnh góc** (kéo 4 nút góc, có kính lúp, hoặc kéo bên trong vùng chọn để di chuyển cả khung), **Xoay trái/phải**, **Ra trước/Ra sau**, **Xóa trang**.
   - **Nhận dạng chữ (OCR)**: bấm để nhận dạng trang hiện tại (hoặc cả tài liệu), xem và sao chép văn bản.
   - **Xuất tài liệu**: chọn chất lượng, mật khẩu, watermark, PDF tìm kiếm được → tải **PDF**, hoặc tải **ảnh ZIP** / **ảnh dài JPG**.
3. Bấm nút quay lại để về thư viện; dùng ô tìm kiếm để lọc theo tên hoặc chữ OCR, đổi kiểu sắp xếp, hoặc xuất/xóa nhanh tài liệu từ thẻ tài liệu.

## 3. Cấu trúc dự án

```
app/
  main.py            FastAPI: REST API + phục vụ giao diện
  services.py        Nghiệp vụ: tạo trang, xử lý ảnh, xoay/chuyển/xóa, OCR, ghép CCCD, xuất PDF/ZIP/ảnh dài
  repository.py      Truy cập SQLite (documents, pages; tìm kiếm & sắp xếp; tự nâng cấp schema)
  ocr.py             OCR Tesseract (tự dò cài đặt, trả thông báo thân thiện khi thiếu)
  config.py          Đường dẫn data/, giới hạn upload/kích thước ảnh, font, VISCAN_OCR_LANG
  assets/            Font Noto Sans (tiếng Việt) cho watermark PDF
  cv/
    geometry.py      Sắp xếp 4 góc, kiểm tra tứ giác lồi, warp phối cảnh, xoay góc
    detect.py        Tự động phát hiện 4 góc tài liệu (nhiều chiến lược + chấm điểm cạnh)
    enhance.py       Các bộ lọc làm sạch ảnh (magic_color, enhance, lighten, print, grayscale, bw)
  static/
    index.html, styles.css, app.js, favicon.svg
data/                (tự tạo khi chạy) viscan.db, originals/, pages/, exports/
tests/
  test_cv.py         Test thuật toán thị giác + bộ lọc với ảnh tổng hợp
  test_api.py        Test API end-to-end (upload → xử lý → OCR → xuất PDF/ZIP/ảnh dài → CCCD → xóa)
run.py               Trình khởi chạy (python run.py)
start.bat            Chạy nhanh trên Windows (tự cài thư viện nếu thiếu)
Dockerfile           Đóng gói chạy bằng Docker (kèm Tesseract vie/eng)
render.yaml          Cấu hình deploy công khai lên Render (Blueprint, gói Free)
.devcontainer/       Cấu hình GitHub Codespaces (chạy thử ngay trên GitHub)
scripts/             Script khởi động server cho Codespaces (codespaces-start.sh)
.github/workflows/   CI: tự chạy pytest khi push
```

## 4. Kiến trúc & luồng dữ liệu

```
Trình duyệt (SPA: trang chủ, camera, soạn tài liệu, canvas kéo góc + kính lúp)
   │  multipart ảnh gốc / 2 mặt CCCD        │ JSON {corners, filter} / {filter} / {position}
   ▼                                         ▼
FastAPI ──► services.create_page ──► cv.detect_document_corners (tìm 4 góc)
        ──► cv.geometry.warp_document (biến đổi phối cảnh)
        ──► cv.enhance.apply_filter (làm sạch ảnh)
        ──► lưu originals/<id>.jpg , pages/<id>.jpg|png ; SQLite viscan.db
        ──► OCR (Tesseract) → pages.ocr_text / ocr_json
        ──► xuất PDF: PyMuPDF ghép trang theo khổ tự động (A4/Letter/khổ nội dung),
            mã hoá AES-256, watermark Noto, lớp text ẩn cho PDF tìm kiếm
        ──► xuất ZIP ảnh / ảnh dài JPG (ghép dọc, tự thu nhỏ nếu quá cao)
```

- **Ảnh gốc** luôn được giữ lại → chỉnh góc/lọc/xoay nhiều lần không làm giảm chất lượng tích luỹ (trừ mỗi lần xoay có mã hoá lại JPEG chất lượng 95).
- **Tác vụ nặng** (giải mã ảnh, phát hiện góc, warp, lọc, OCR, xuất file) chạy trong threadpool để không chặn vòng lặp sự kiện.
- **Cache**: file media có URL kèm `?v=<phiên bản>` nên trình duyệt cache lâu dài; mỗi lần xử lý lại sinh phiên bản mới. File xuất có `Cache-Control: no-store` và được dọn dần (chỉ giữ file mới nhất mỗi loại).
- **OCR**: `app/ocr.py` dò `tesseract` + `pytesseract` một lần rồi lưu trạng thái; nếu thiếu → API trả 503 kèm hướng dẫn; đổi góc cắt/xoay thật sự sẽ xóa OCR cũ của trang (đổi lọc không xóa).
- **Khổ giấy PDF tự động** (`services.detect_paper_size`): tỉ lệ ~1.414 → A4 (đảo ngang nếu trang nằm ngang); ~1.294 → Letter; ~1.647 → Legal; còn lại (hoá đơn dài, ảnh, thiệp…) → trang đúng tỉ lệ ảnh với cạnh dài 841.89 pt.

### Thuật toán chính

- **Phát hiện góc** (`app/cv/detect.py`): tạo ứng viên tứ giác từ (1) Canny với ngưỡng thích nghi theo median + đóng morphology nhiều mức, (2) Canny ngưỡng thấp, (3) ngưỡng Otsu hai chiều, (4) `minAreaRect` của các contour lớn. Mỗi ứng viên được chấm điểm bằng **độ mạnh gradient dọc theo 4 cạnh** (lấy mẫu dày đặc, chịu được lệch ±1.5px) và **tỉ lệ diện tích**. Nếu không có ứng viên đủ tin cậy → trả về toàn bộ khung ảnh để người dùng tự kéo góc.
- **Làm phẳng** (`geometry.py`): sắp góc tl/tr/br/bl bằng tổng–hiệu toạ độ, tính kích thước đích từ độ dài các cạnh đối diện, `getPerspectiveTransform` + `warpPerspective`, giới hạn 64MP.
- **Magic Color**: ước lượng nền chiếu sáng ở độ phân giải thấp (morphological closing + blur) → chia ảnh cho nền để khử bóng đổ → cân trắng gray-world có kiểm soát → giãn tương phản theo percentile độ sáng → tăng bão hoà → unsharp mask. **Làm sáng** nâng gamma/nền cho trang tối; **In sắc nét** khử nền màu + tăng tương phản kiểu bản in.
- **Đen trắng**: sau khử bóng đổ → giãn tương phản → Gaussian + median blur → ngưỡng Otsu cộng thêm biên độ nhỏ để giữ nét mảnh.
- **Ghép CCCD** (`services.create_id_card_page`): với mỗi mặt, thử phát hiện thẻ; nếu tứ giác hợp lệ thì làm phẳng, nếu không thì dùng ảnh đã cắt theo tỉ lệ thẻ; bo góc + đổ bóng rồi đặt cân đối trên nền A4 trắng 1654×2339.
- **Watermark**: ảnh PNG chữ chéo (font Noto Sans, hỗ trợ tiếng Việt) chèn lên từng trang; **PDF tìm kiếm**: lớp text ẩn (`render_mode=3`) phủ lên vùng chữ OCR.

## 5. API tóm tắt

Tất cả API và `/media/...` đều giới hạn theo khách (cookie `viscan_uid`); tài nguyên của khách khác trả 404.

| Method | Đường dẫn | Chức năng |
|---|---|---|
| GET | `/api/documents?q=&sort=updated\|created\|title\|pages` | Danh sách tài liệu (kèm `page_count`, `thumbnail_url`, `has_text`); `q` tìm theo tên + chữ OCR |
| POST | `/api/documents` | Tạo tài liệu mới `{title?}` |
| GET | `/api/documents/{id}` | Chi tiết tài liệu + danh sách trang |
| PATCH | `/api/documents/{id}` | Đổi tên `{title}` |
| DELETE | `/api/documents/{id}` | Xóa tài liệu và toàn bộ file |
| POST | `/api/documents/{id}/pages` | Upload ảnh (multipart `file`) → tự cắt góc, làm phẳng, lọc mặc định |
| POST | `/api/documents/{id}/id-card` | Ghép CCCD (multipart `front`, `back`, `filter?`) → tạo trang A4 |
| POST | `/api/documents/{id}/process-all` | `{filter}` → đổi bộ lọc cho tất cả trang |
| POST | `/api/documents/{id}/ocr?force=false` | Nhận dạng chữ các trang chưa có OCR (hoặc tất cả nếu `force=true`) |
| GET | `/api/documents/{id}/export.pdf?quality=small\|medium\|high&password=&watermark=&searchable=1` | Xuất PDF (khổ tự động, mã hoá AES-256 nếu có mật khẩu, watermark, lớp text ẩn) |
| GET | `/api/documents/{id}/export.zip` | Xuất ảnh JPEG từng trang + `van-ban-ocr.txt` (nếu có OCR) |
| GET | `/api/documents/{id}/export.long.jpg?width=1080` | Xuất ảnh dài ghép dọc các trang |
| GET | `/api/pages/{id}` | Thông tin một trang |
| POST | `/api/pages/{id}/process` | `{corners?: [[x,y]×4], filter?}` → cắt lại / đổi bộ lọc (xoá OCR nếu góc thay đổi) |
| POST | `/api/pages/{id}/rotate` | `{direction: "cw" \| "ccw"}` (xoá OCR của trang) |
| POST | `/api/pages/{id}/move` | `{direction: "left" \| "right"}` |
| POST | `/api/pages/{id}/reorder` | `{position}` → kéo–thả đổi vị trí trang |
| GET | `/api/pages/{id}/text` | Văn bản OCR đã lưu của trang |
| POST | `/api/pages/{id}/ocr?force=true` | Nhận dạng lại chữ cho trang |
| DELETE | `/api/pages/{id}` | Xóa trang |
| GET | `/api/filters`, `/api/ocr/status`, `/api/health` | Danh sách bộ lọc, trạng thái OCR, kiểm tra tình trạng |
| GET | `/` , `/media/{originals\|pages}/{file}` | Giao diện, file ảnh |

Tài liệu API tương tác: mở `http://127.0.0.1:8000/docs` khi đang chạy.

## 6. Giới hạn hiện tại & lộ trình gợi ý

Đã có trong bản 0.2: camera quét trong app + chụp liên tiếp, 7 bộ lọc, OCR tiếng Việt/Anh, PDF tìm kiếm được, mật khẩu + watermark, ZIP + ảnh dài, ghép CCCD, kéo–thả trang, tìm kiếm & sắp xếp thư viện.

Chưa làm / gợi ý tiếp theo:

- **OCR nâng cao & Document AI**: trích xuất hoá đơn, bảng biểu ra Excel/Word, nhận diện loại giấy tờ, dịch văn bản.
- **Dewarp trang cong** (sách gáy dày), khử lóa/glare, khử bleed-through, chống nhiễu moiré; tự chụp khi phát hiện ổn định (smart capture).
- **Tài khoản, đồng bộ đám mây, chia sẻ liên kết có thời hạn, ký số, nén PDF nâng cao.**
- **Backend quy mô lớn**: object storage, message queue, GPU/autoscaling, CDN, hàng đợi OCR nền cho tài liệu nhiều trang.
- **Tuân thủ**: ISO/IEC 27001/27701, GDPR/Nghị định 13/2023 — cần bổ sung khi đưa lên dịch vụ trực tuyến.
- **Monetization**: freemium/paywall, quảng cáo, thống kê chất lượng (tỉ lệ auto-crop đúng, CER/WER, p95).

## 7. Ghi chú kỹ thuật

- Thư mục dữ liệu mặc định là `./data`; đổi bằng biến môi trường `VISCAN_DATA_DIR`.
- Giới hạn upload 40MB/ảnh, ảnh tối đa ~120 megapixel.
- Ảnh được lưu theo chuẩn hoá: tự xoay theo EXIF, PNG trong suốt đổ nền trắng, lưu JPEG chất lượng 95.
- Xoá trang/tài liệu sẽ xoá luôn file ảnh liên quan trên đĩa.
- OCR: `VISCAN_OCR_LANG` (mặc định `vie+eng`); app cần tìm thấy lệnh `tesseract` trong `PATH` (Docker image đã cài sẵn).
- Ảnh dài JPG có chiều cao tối đa 28 000 px (tự thu nhỏ chiều rộng nếu vượt).
- PDF có mật khẩu dùng mã hoá AES-256: cho phép in, in chất lượng cao, sao chép và trợ năng; chặn sửa/ghi chú. Mật khẩu **không được lưu** ở server.
- Giao diện tiếng Việt, tối ưu cảm ứng (pointer events, kính lúp, vùng chạm lớn, bố cục mobile riêng).
