"""ViScan - FastAPI: REST API + phục vụ giao diện web tĩnh."""
from __future__ import annotations

import re
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import config, repository as repo, services
from .services import ServiceError

_MEDIA_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
_MEDIA_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}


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


# --------------------------------- tài liệu ---------------------------------


@app.get("/api/documents")
def get_documents() -> dict:
    return {"documents": services.list_documents()}


@app.post("/api/documents", status_code=201)
def post_document(payload: DocumentCreate | None = None) -> dict:
    return services.create_document(payload.title if payload else None)


@app.get("/api/documents/{doc_id}")
def get_document(doc_id: str) -> dict:
    return services.get_document_detail(doc_id)


@app.patch("/api/documents/{doc_id}")
def patch_document(doc_id: str, payload: DocumentUpdate) -> dict:
    return services.rename_document(doc_id, payload.title)


@app.delete("/api/documents/{doc_id}")
def remove_document(doc_id: str) -> dict:
    services.delete_document(doc_id)
    return {"ok": True}


@app.post("/api/documents/{doc_id}/pages", status_code=201)
async def upload_page(doc_id: str, file: UploadFile = File(...)) -> dict:
    data = await file.read(config.MAX_UPLOAD_BYTES + 1)
    if len(data) > config.MAX_UPLOAD_BYTES:
        limit_mb = config.MAX_UPLOAD_BYTES // (1024 * 1024)
        raise ServiceError(f"Ảnh quá lớn. Mỗi ảnh tối đa {limit_mb}MB.", 413)
    return await run_in_threadpool(services.create_page, doc_id, data)


@app.get("/api/documents/{doc_id}/export.pdf")
async def export_document_pdf(doc_id: str) -> FileResponse:
    path, filename = await run_in_threadpool(services.export_pdf, doc_id)
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=filename,
        headers={"Cache-Control": "no-store"},
    )


# ----------------------------------- trang -----------------------------------


@app.get("/api/pages/{page_id}")
def get_page(page_id: str) -> dict:
    return services.get_page(page_id)


@app.post("/api/pages/{page_id}/process")
async def process_page(page_id: str, payload: ProcessRequest) -> dict:
    return await run_in_threadpool(services.process_page, page_id, payload.corners, payload.filter)


@app.post("/api/pages/{page_id}/rotate")
async def rotate_page(page_id: str, payload: RotateRequest) -> dict:
    return await run_in_threadpool(services.rotate_page, page_id, payload.direction)


@app.post("/api/pages/{page_id}/move")
async def move_page(page_id: str, payload: MoveRequest) -> dict:
    pages = await run_in_threadpool(services.move_page, page_id, payload.direction)
    return {"pages": pages}


@app.delete("/api/pages/{page_id}")
def remove_page(page_id: str) -> dict:
    services.delete_page(page_id)
    return {"ok": True}


# ------------------------------ file media tĩnh ------------------------------


@app.get("/media/{kind}/{filename}")
def get_media(kind: str, filename: str) -> FileResponse:
    if kind not in ("originals", "pages") or not _MEDIA_RE.match(filename) or filename.startswith("."):
        raise HTTPException(status_code=404, detail="Không tìm thấy file.")
    base = config.ORIGINALS_DIR if kind == "originals" else config.PAGES_DIR
    path = (base / filename).resolve()
    if path.parent != base.resolve() or not path.is_file():
        raise HTTPException(status_code=404, detail="Không tìm thấy file.")
    media_type = _MEDIA_TYPES.get(path.suffix.lower(), "application/octet-stream")
    # URL luôn kèm ?v=<phiên bản> nên có thể cache lâu dài
    return FileResponse(path, media_type=media_type, headers={"Cache-Control": "public, max-age=31536000, immutable"})
