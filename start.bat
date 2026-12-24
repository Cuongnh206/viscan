@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONUTF8=1
where python >nul 2>nul
if errorlevel 1 (
  echo Khong tim thay Python. Hay cai Python 3.10+ tai https://www.python.org/downloads/
  pause
  exit /b 1
)
python -c "import fastapi, uvicorn, cv2, PIL, fitz" >nul 2>nul
if errorlevel 1 (
  echo Dang cai thu vien lan dau...
  python -m pip install -r requirements.txt
  if errorlevel 1 (
    echo Cai thu vien that bai. Kiem tra ket noi mang roi thu lai.
    pause
    exit /b 1
  )
)
python run.py %*
