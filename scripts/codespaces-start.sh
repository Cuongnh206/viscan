#!/usr/bin/env bash
# Tự khởi động ViScan trong GitHub Codespaces (hoặc bất kỳ devcontainer Linux nào).
# An toàn khi gọi nhiều lần: nếu cổng 8000 đã phục vụ thì bỏ qua.
set -u

cd "$(dirname "$0")/.." || exit 1
mkdir -p data

port="${VISCAN_PORT:-8000}"

# Nếu server đã chạy sẵn thì không làm gì thêm
if python - "$port" <<'PY'
import socket, sys
port = int(sys.argv[1])
s = socket.socket()
s.settimeout(0.35)
try:
    if s.connect_ex(("127.0.0.1", port)) == 0:
        sys.exit(0)
finally:
    s.close()
sys.exit(1)
PY
then
  echo "ViScan đã chạy sẵn trên cổng $port"
  exit 0
fi

# Thiếu thư viện thì cài (phòng khi postCreateCommand bị bỏ qua)
if ! python -c "import fastapi, uvicorn, cv2, PIL, fitz" >/dev/null 2>&1; then
  echo "Đang cài thư viện Python..."
  python -m pip install -q -r requirements.txt || exit 1
fi

# Dọn tiến trình cũ nếu có (không chết hẳn nhưng vẫn giữ file pid)
if [ -f /tmp/viscan.pid ]; then
  kill "$(cat /tmp/viscan.pid)" 2>/dev/null || true
  rm -f /tmp/viscan.pid
fi

# Bind 0.0.0.0 để cổng chuyển tiếp của Codespaces luôn nhìn thấy server
# (Codespaces vẫn yêu cầu đăng nhập để mở cổng, nên an toàn trong container).
if command -v setsid >/dev/null 2>&1; then
  setsid nohup python -u run.py --no-browser --lan --port "$port" > /tmp/viscan.log 2>&1 < /dev/null &
else
  nohup python -u run.py --no-browser --lan --port "$port" > /tmp/viscan.log 2>&1 < /dev/null &
fi
echo $! > /tmp/viscan.pid

# Chờ tối đa ~15 giây để xác nhận server đã lên
for _ in $(seq 1 30); do
  if python - "$port" <<'PY'
import socket, sys
s = socket.socket()
s.settimeout(0.25)
try:
    ok = s.connect_ex(("127.0.0.1", int(sys.argv[1]))) == 0
finally:
    s.close()
sys.exit(0 if ok else 1)
PY
  then
    echo "ViScan đã sẵn sàng trên cổng $port (log: /tmp/viscan.log)"
    exit 0
  fi
  sleep 0.5
done

echo "ViScan chưa lên được trên cổng $port. Xem log: /tmp/viscan.log"
exit 0
