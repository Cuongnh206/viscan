"""Truy cập SQLite cho ViScan (documents, pages)."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from typing import Iterator

from . import config

_SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id          TEXT PRIMARY KEY,
    title       TEXT NOT NULL,
    owner_id    TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pages (
    id             TEXT PRIMARY KEY,
    document_id    TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    position       INTEGER NOT NULL,
    original_file  TEXT NOT NULL,
    processed_file TEXT NOT NULL,
    width          INTEGER NOT NULL,
    height         INTEGER NOT NULL,
    corners        TEXT NOT NULL,
    filter         TEXT NOT NULL,
    ocr_text       TEXT NOT NULL DEFAULT '',
    ocr_json       TEXT NOT NULL DEFAULT '',
    created_at     TEXT NOT NULL,
    updated_at     TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_pages_document ON pages(document_id, position);
"""


@contextmanager
def connection() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(str(config.DB_PATH), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with connection() as conn:
        conn.executescript(_SCHEMA)
        # Nâng cấp DB cũ (tạo trước khi có tính năng tách dữ liệu theo khách): thêm cột owner_id
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(documents)").fetchall()}
        if "owner_id" not in columns:
            conn.execute("ALTER TABLE documents ADD COLUMN owner_id TEXT NOT NULL DEFAULT ''")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_documents_owner ON documents(owner_id, updated_at)")
        # Nâng cấp DB cũ: thêm cột lưu kết quả OCR (văn bản + toạ độ dòng)
        page_columns = {row["name"] for row in conn.execute("PRAGMA table_info(pages)").fetchall()}
        if "ocr_text" not in page_columns:
            conn.execute("ALTER TABLE pages ADD COLUMN ocr_text TEXT NOT NULL DEFAULT ''")
        if "ocr_json" not in page_columns:
            conn.execute("ALTER TABLE pages ADD COLUMN ocr_json TEXT NOT NULL DEFAULT ''")


def _row(row: sqlite3.Row | None) -> dict | None:
    return dict(row) if row is not None else None


# ----------------------------- documents -----------------------------


def create_document(doc_id: str, title: str, now: str, owner_id: str) -> dict:
    with connection() as conn:
        conn.execute(
            "INSERT INTO documents (id, title, owner_id, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (doc_id, title, owner_id, now, now),
        )
    return {"id": doc_id, "title": title, "owner_id": owner_id, "created_at": now, "updated_at": now}


def get_document(doc_id: str) -> dict | None:
    with connection() as conn:
        return _row(conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone())


_DOC_SORTS = {
    "updated": "d.updated_at DESC, d.created_at DESC",
    "created": "d.created_at DESC",
    "title": "d.title COLLATE NOCASE ASC, d.updated_at DESC",
    "pages": "page_count DESC, d.updated_at DESC",
}


def _like_pattern(text: str) -> str:
    """Bọc mẫu LIKE, thoát ký tự đại diện (% _ \\) để người dùng gõ gì khớp đúng nấy."""
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def list_documents(owner_id: str, q: str = "", sort: str = "updated") -> list[dict]:
    """Danh sách tài liệu của một khách; `q` tìm trong tiêu đề và văn bản OCR của các trang."""
    order = _DOC_SORTS.get(sort, _DOC_SORTS["updated"])
    where = ["d.owner_id = ?"]
    params: list = [owner_id]
    query = (q or "").strip()
    if query:
        pattern = _like_pattern(query)
        where.append(
            "(d.title LIKE ? ESCAPE '\\' OR EXISTS ("
            "SELECT 1 FROM pages p WHERE p.document_id = d.id AND p.ocr_text LIKE ? ESCAPE '\\'))"
        )
        params.extend([pattern, pattern])
    sql = f"""
        SELECT d.*,
               (SELECT COUNT(*) FROM pages p WHERE p.document_id = d.id) AS page_count,
               EXISTS (SELECT 1 FROM pages p WHERE p.document_id = d.id AND p.ocr_text != '') AS has_text
        FROM documents d
        WHERE {' AND '.join(where)}
        ORDER BY {order}
    """
    with connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


def count_documents_with_title(title: str, owner_id: str) -> int:
    with connection() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS c FROM documents WHERE title = ? AND owner_id = ?", (title, owner_id)
        ).fetchone()
    return int(row["c"])


def claim_legacy_documents(owner_id: str) -> int:
    """Tài liệu tạo từ bản cũ (owner_id rỗng) được giao cho khách truy cập đầu tiên."""
    with connection() as conn:
        cur = conn.execute("UPDATE documents SET owner_id = ? WHERE owner_id = ''", (owner_id,))
    return cur.rowcount


def update_document_title(doc_id: str, title: str, now: str, owner_id: str) -> bool:
    with connection() as conn:
        cur = conn.execute(
            "UPDATE documents SET title = ?, updated_at = ? WHERE id = ? AND owner_id = ?",
            (title, now, doc_id, owner_id),
        )
    return cur.rowcount > 0


def touch_document(doc_id: str, now: str) -> None:
    with connection() as conn:
        conn.execute("UPDATE documents SET updated_at = ? WHERE id = ?", (now, doc_id))


def delete_document(doc_id: str, owner_id: str) -> bool:
    with connection() as conn:
        # Xoá trang tường minh (DB cũ có thể không có FK ON DELETE CASCADE) rồi mới xoá tài liệu.
        conn.execute(
            "DELETE FROM pages WHERE document_id IN (SELECT id FROM documents WHERE id = ? AND owner_id = ?)",
            (doc_id, owner_id),
        )
        cur = conn.execute("DELETE FROM documents WHERE id = ? AND owner_id = ?", (doc_id, owner_id))
    return cur.rowcount > 0


# ------------------------------- pages -------------------------------


def create_page(record: dict) -> dict:
    rec = {"ocr_text": "", "ocr_json": "", **record}
    with connection() as conn:
        conn.execute(
            """
            INSERT INTO pages (id, document_id, position, original_file, processed_file,
                               width, height, corners, filter, ocr_text, ocr_json, created_at, updated_at)
            VALUES (:id, :document_id, :position, :original_file, :processed_file,
                    :width, :height, :corners, :filter, :ocr_text, :ocr_json, :created_at, :updated_at)
            """,
            rec,
        )
    return rec


def get_page(page_id: str) -> dict | None:
    with connection() as conn:
        return _row(conn.execute("SELECT * FROM pages WHERE id = ?", (page_id,)).fetchone())


def list_pages(doc_id: str) -> list[dict]:
    with connection() as conn:
        rows = conn.execute(
            "SELECT * FROM pages WHERE document_id = ? ORDER BY position ASC, created_at ASC", (doc_id,)
        ).fetchall()
    return [dict(r) for r in rows]


def first_page(doc_id: str) -> dict | None:
    with connection() as conn:
        row = conn.execute(
            "SELECT * FROM pages WHERE document_id = ? ORDER BY position ASC, created_at ASC LIMIT 1",
            (doc_id,),
        ).fetchone()
    return _row(row)


def find_page_by_media_file(kind: str, filename: str) -> dict | None:
    """Tìm trang sở hữu file media (kèm owner_id của tài liệu) để kiểm tra quyền truy cập."""
    column = "original_file" if kind == "originals" else "processed_file"
    with connection() as conn:
        row = conn.execute(
            f"""
            SELECT p.id, d.owner_id AS owner_id
            FROM pages p JOIN documents d ON d.id = p.document_id
            WHERE p.{column} = ?
            LIMIT 1
            """,
            (filename,),
        ).fetchone()
    return _row(row)


def next_position(doc_id: str) -> int:
    with connection() as conn:
        row = conn.execute(
            "SELECT COALESCE(MAX(position), -1) + 1 AS pos FROM pages WHERE document_id = ?", (doc_id,)
        ).fetchone()
    return int(row["pos"])


def update_page(page_id: str, fields: dict) -> bool:
    if not fields:
        return False
    cols = ", ".join(f"{k} = :{k}" for k in fields)
    params = dict(fields)
    params["_id"] = page_id
    with connection() as conn:
        cur = conn.execute(f"UPDATE pages SET {cols} WHERE id = :_id", params)
    return cur.rowcount > 0


def delete_page(page_id: str) -> dict | None:
    """Xoá trang và đánh lại số thứ tự các trang còn lại. Trả về bản ghi đã xoá."""
    with connection() as conn:
        row = _row(conn.execute("SELECT * FROM pages WHERE id = ?", (page_id,)).fetchone())
        if row is None:
            return None
        conn.execute("DELETE FROM pages WHERE id = ?", (page_id,))
        rows = conn.execute(
            "SELECT id FROM pages WHERE document_id = ? ORDER BY position ASC, created_at ASC",
            (row["document_id"],),
        ).fetchall()
        for i, r in enumerate(rows):
            conn.execute("UPDATE pages SET position = ? WHERE id = ?", (i, r["id"]))
    return row


def reorder_page(doc_id: str, page_id: str, new_position: int) -> bool:
    """Chuyển một trang tới vị trí `new_position` (0-based) và đánh lại số thứ tự các trang còn lại."""
    with connection() as conn:
        rows = conn.execute(
            "SELECT id FROM pages WHERE document_id = ? ORDER BY position ASC, created_at ASC", (doc_id,)
        ).fetchall()
        ids = [r["id"] for r in rows]
        if page_id not in ids:
            return False
        ids.remove(page_id)
        idx = max(0, min(len(ids), int(new_position)))
        ids.insert(idx, page_id)
        for i, pid in enumerate(ids):
            conn.execute("UPDATE pages SET position = ? WHERE id = ?", (i, pid))
    return True


def swap_positions(doc_id: str, page_a: str, pos_a: int, page_b: str, pos_b: int) -> None:
    with connection() as conn:
        # đặt tạm vị trí âm để không đụng ràng buộc nào (nếu có) rồi hoán đổi
        conn.execute("UPDATE pages SET position = ? WHERE id = ?", (-1 - pos_a, page_a))
        conn.execute("UPDATE pages SET position = ? WHERE id = ?", (pos_a, page_b))
        conn.execute("UPDATE pages SET position = ? WHERE id = ?", (pos_b, page_a))
