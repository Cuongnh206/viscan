"""ViScan - FastAPI: REST API + phục vụ giao diện web tĩnh."""
from __future__ import annotations

import re
import secrets
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import config, ocr, repository as repo, services
from .services import ServiceError

_MEDIA_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
_MEDIA_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}

# Định danh khách ẩn danh lưu trong cookie HttpOnly — mỗi khách có thư viện tài liệu riêng.
_VISITOR_COOKIE = "viscan_uid"
_VISITOR_RE = re.compile(r"^[0-9a-f]{32}$")
_VISITOR_COOKIE_MAX_AGE = 365 * 24 * 3600


@asynccontextmanager
async def lifespan(_: FastAPI):
    config.ensure_dirs()
    repo.init_db()
    yield


app = FastAPI(
    title=config.APP_NAME,
    description="Ứng dụng scan tài liệu: tự cắt góc, làm phẳng, làm sạch ảnh và xuất PDF.",
    version=config.APP_VERSION,
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory=str(config.STATIC_DIR)), name="static")


@app.exception_handler(ServiceError)
async def _service_error_handler(_: Request, exc: ServiceError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


def _is_personal_path(path: str) -> bool:
    return path == "/" or path.startswith("/api/") or path.startswith("/media/")


@app.middleware("http")
async def visitor_middleware(request: Request, call_next):
    """Cấp cookie ẩn danh cho mỗi khách để ai cũng có thư viện tài liệu riêng."""
    if not _is_personal_path(request.url.path):
        return await call_next(request)

    uid = request.cookies.get(_VISITOR_COOKIE)
    is_new = not (uid and _VISITOR_RE.match(uid))
    if is_new:
        uid = secrets.token_hex(16)
        try:
            # Tài liệu còn sót từ bản cũ (chưa có chủ) được giao cho khách đầu tiên mở app
            await run_in_threadpool(repo.claim_legacy_documents, uid)
        except Exception:
            pass  # DB chưa sẵn sàng (request trước khi lifespan chạy) — bỏ qua
    request.state.visitor_id = uid
    response = await call_next(request)
    if is_new:
        response.set_cookie(
            _VISITOR_COOKIE,
            uid,
            max_age=_VISITOR_COOKIE_MAX_AGE,
            httponly=True,
            samesite="lax",
            path="/",
        )
    return response


def _owner(request: Request) -> str:
    uid = getattr(request.state, "visitor_id", None)
    if not uid:
        raise ServiceError("Phiên truy cập không hợp lệ. Hãy tải lại trang.", 400)
    return uid


# ----------------------------- request models -----------------------------


class DocumentCreate(BaseModel):
    title: str | None = None


class DocumentUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=120)


class ProcessRequest(BaseModel):
    corners: list[list[float]] | None = None
    filter: str | None = None


class RotateRequest(BaseModel):
    direction: Literal["cw", "ccw"]


class MoveRequest(BaseModel):
    direction: Literal["left", "right"]


class ReorderRequest(BaseModel):
    position: int = Field(ge=0)


class ProcessAllRequest(BaseModel):
    filter: str


# --------------------------------- giao diện ---------------------------------


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(config.STATIC_DIR / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> FileResponse:
    return FileResponse(config.STATIC_DIR / "favicon.svg", media_type="image/svg+xml")


# ---------------------------------- hệ thống ----------------------------------


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "app": config.APP_NAME, "version": config.APP_VERSION}


@app.get("/api/filters")
def list_filters() -> dict:
    from .cv import DEFAULT_FILTER, FILTERS

    return {"default": DEFAULT_FILTER, "filters": [{"id": k, "label": v} for k, v in FILTERS.items()]}


@app.get("/api/ocr/status")
def ocr_status() -> dict:
    return ocr.status()


# --------------------------------- tài liệu ---------------------------------


@app.get("/api/documents")
def get_documents(request: Request, q: str = "", sort: str = "updated") -> dict:
    return {"documents": services.list_documents(_owner(request), q=q, sort=sort)}


@app.post("/api/documents", status_code=201)
def post_document(request: Request, payload: DocumentCreate | None = None) -> dict:
    return services.create_document(_owner(request), payload.title if payload else None)


@app.get("/api/documents/{doc_id}")
def get_document(doc_id: str, request: Request) -> dict:
    return services.get_document_detail(doc_id, _owner(request))


@app.patch("/api/documents/{doc_id}")
def patch_document(doc_id: str, payload: DocumentUpdate, request: Request) -> dict:
    return services.rename_document(doc_id, payload.title, _owner(request))


@app.delete("/api/documents/{doc_id}")
def remove_document(doc_id: str, request: Request) -> dict:
    services.delete_document(doc_id, _owner(request))
    return {"ok": True}


@app.post("/api/documents/{doc_id}/pages", status_code=201)
async def upload_page(doc_id: str, request: Request, file: UploadFile = File(...)) -> dict:
    owner = _owner(request)
    data = await file.read(config.MAX_UPLOAD_BYTES + 1)
    if len(data) > config.MAX_UPLOAD_BYTES:
        limit_mb = config.MAX_UPLOAD_BYTES // (1024 * 1024)
        raise ServiceError(f"Ảnh quá lớn. Mỗi ảnh tối đa {limit_mb}MB.", 413)
    return await run_in_threadpool(services.create_page, doc_id, data, owner)


@app.post("/api/documents/{doc_id}/id-card", status_code=201)
async def upload_id_card(
    doc_id: str,
    request: Request,
    front: UploadFile = File(...),
    back: UploadFile = File(...),
    filter: str | None = Form(None),
) -> dict:
    """Ghép mặt trước + mặt sau CCCD/CMND thành một trang A4."""
    owner = _owner(request)
    front_bytes = await front.read(config.MAX_UPLOAD_BYTES + 1)
    back_bytes = await back.read(config.MAX_UPLOAD_BYTES + 1)
    limit_mb = config.MAX_UPLOAD_BYTES // (1024 * 1024)
    if len(front_bytes) > config.MAX_UPLOAD_BYTES or len(back_bytes) > config.MAX_UPLOAD_BYTES:
        raise ServiceError(f"Ảnh quá lớn. Mỗi ảnh tối đa {limit_mb}MB.", 413)
    return await run_in_threadpool(
        services.create_id_card_page, doc_id, front_bytes, back_bytes, owner, filter
    )


@app.post("/api/documents/{doc_id}/process-all")
async def process_all_pages(doc_id: str, payload: ProcessAllRequest, request: Request) -> dict:
    owner = _owner(request)
    return await run_in_threadpool(services.process_all_pages, doc_id, payload.filter, owner)


@app.post("/api/documents/{doc_id}/ocr")
async def ocr_document(doc_id: str, request: Request, force: bool = False) -> dict:
    owner = _owner(request)
    return await run_in_threadpool(services.ocr_document, doc_id, owner, force)


@app.get("/api/documents/{doc_id}/export.pdf")
async def export_document_pdf(
    doc_id: str,
    request: Request,
    quality: Literal["small", "medium", "high"] = "high",
    password: str = "",
    watermark: str = "",
    searchable: bool = True,
) -> FileResponse:
    owner = _owner(request)
    path, filename = await run_in_threadpool(
        services.export_pdf, doc_id, owner, quality, password, watermark, searchable
    )
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=filename,
        headers={"Cache-Control": "no-store"},
    )


@app.get("/api/documents/{doc_id}/export.zip")
async def export_document_zip(doc_id: str, request: Request) -> FileResponse:
    owner = _owner(request)
    path, filename = await run_in_threadpool(services.export_zip, doc_id, owner)
    return FileResponse(
        path,
        media_type="application/zip",
        filename=filename,
        headers={"Cache-Control": "no-store"},
    )


@app.get("/api/documents/{doc_id}/export.long.jpg")
async def export_document_long_image(doc_id: str, request: Request, width: int = 1080) -> FileResponse:
    owner = _owner(request)
    path, filename = await run_in_threadpool(services.export_long_image, doc_id, owner, width)
    return FileResponse(
        path,
        media_type="image/jpeg",
        filename=filename,
        headers={"Cache-Control": "no-store"},
    )


# ----------------------------------- trang -----------------------------------


@app.get("/api/pages/{page_id}")
def get_page(page_id: str, request: Request) -> dict:
    return services.get_page(page_id, _owner(request))


@app.post("/api/pages/{page_id}/process")
async def process_page(page_id: str, payload: ProcessRequest, request: Request) -> dict:
    owner = _owner(request)
    return await run_in_threadpool(services.process_page, page_id, payload.corners, payload.filter, owner)


@app.post("/api/pages/{page_id}/rotate")
async def rotate_page(page_id: str, payload: RotateRequest, request: Request) -> dict:
    owner = _owner(request)
    return await run_in_threadpool(services.rotate_page, page_id, payload.direction, owner)


@app.post("/api/pages/{page_id}/move")
async def move_page(page_id: str, payload: MoveRequest, request: Request) -> dict:
    owner = _owner(request)
    pages = await run_in_threadpool(services.move_page, page_id, payload.direction, owner)
    return {"pages": pages}


@app.post("/api/pages/{page_id}/reorder")
async def reorder_page(page_id: str, payload: ReorderRequest, request: Request) -> dict:
    owner = _owner(request)
    pages = await run_in_threadpool(services.reorder_page, page_id, payload.position, owner)
    return {"pages": pages}


@app.get("/api/pages/{page_id}/text")
def get_page_text(page_id: str, request: Request) -> dict:
    return services.get_page_text(page_id, _owner(request))


@app.post("/api/pages/{page_id}/ocr")
async def ocr_page(page_id: str, request: Request, force: bool = True) -> dict:
    owner = _owner(request)
    return await run_in_threadpool(services.ocr_page, page_id, owner, force)


@app.delete("/api/pages/{page_id}")
def remove_page(page_id: str, request: Request) -> dict:
    services.delete_page(page_id, _owner(request))
    return {"ok": True}


# ------------------------------ file media tĩnh ------------------------------


@app.get("/media/{kind}/{filename}")
def get_media(kind: str, filename: str, request: Request) -> FileResponse:
    if kind not in ("originals", "pages") or not _MEDIA_RE.match(filename) or filename.startswith("."):
        raise HTTPException(status_code=404, detail="Không tìm thấy file.")
    base = config.ORIGINALS_DIR if kind == "originals" else config.PAGES_DIR
    path = (base / filename).resolve()
    if path.parent != base.resolve() or not path.is_file():
        raise HTTPException(status_code=404, detail="Không tìm thấy file.")
    # Chỉ chủ của trang mới được xem file (người khác nhận 404 như file không tồn tại)
    page = repo.find_page_by_media_file(kind, filename)
    if page is None or page["owner_id"] != _owner(request):
        raise HTTPException(status_code=404, detail="Không tìm thấy file.")
    media_type = _MEDIA_TYPES.get(path.suffix.lower(), "application/octet-stream")
    # URL luôn kèm ?v=<phiên bản> nên trình duyệt của chủ có thể cache lâu dài (private: không cache dùng chung)
    return FileResponse(path, media_type=media_type, headers={"Cache-Control": "private, max-age=31536000, immutable"})
