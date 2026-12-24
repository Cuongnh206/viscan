FROM python:3.12-slim

# Tesseract OCR + gói tiếng Việt/Anh cho tính năng nhận dạng chữ & PDF tìm kiếm được
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-vie tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY run.py .

ENV PYTHONUTF8=1 \
    VISCAN_DATA_DIR=/data \
    VISCAN_MAX_SIDE=3200 \
    PORT=8000
VOLUME ["/data"]
EXPOSE 8000

# Nhiều nền tảng (Render, Railway, Cloud Run...) cấp cổng qua biến PORT; mặc định 8000 khi chạy local.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
