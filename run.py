"""Khởi chạy ViScan: python run.py [--port 8000] [--lan] [--no-browser]"""
from __future__ import annotations

import argparse
import sys
import threading
import time
import webbrowser


def _force_utf8_output() -> None:
    """Tránh UnicodeEncodeError khi stdout/stderr bị chuyển hướng (file, pipe, log).

    Ví dụ trên Windows (cp1252) hoặc container Linux đặt locale không phải UTF-8.
    """
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def main() -> None:
    _force_utf8_output()
    parser = argparse.ArgumentParser(description="Chạy ViScan — web app scan tài liệu")
    parser.add_argument("--port", type=int, default=8000, help="Cổng (mặc định 8000)")
    parser.add_argument("--lan", action="store_true", help="Mở 0.0.0.0 để điện thoại cùng Wi-Fi truy cập được")
    parser.add_argument("--no-browser", action="store_true", help="Không tự mở trình duyệt")
    args = parser.parse_args()

    try:
        import uvicorn  # noqa: F401
    except ImportError:
        print("Thiếu thư viện. Hãy chạy trước: python -m pip install -r requirements.txt")
        sys.exit(1)

    host = "0.0.0.0" if args.lan else "127.0.0.1"
    url = f"http://127.0.0.1:{args.port}"
    if not args.no_browser:
        def _open() -> None:
            time.sleep(1.2)
            try:
                webbrowser.open(url)
            except Exception:
                pass

        threading.Thread(target=_open, daemon=True).start()

    print(f"ViScan đang chạy tại {url}")
    if args.lan:
        print(f"Điện thoại cùng Wi-Fi: http://<IP-máy-tính>:{args.port}")
    print("Nhấn Ctrl+C để dừng.")
    import uvicorn

    uvicorn.run("app.main:app", host=host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
