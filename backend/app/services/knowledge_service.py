from __future__ import annotations

import json
import logging
import math
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from ..config import settings
from ..database import engine
from ..models import Course, CourseDocument, DocumentChunk
from ..time_utils import format_local_datetime, utc_now

logger = logging.getLogger(__name__)

EMBED_TIMEOUT = httpx.Timeout(connect=8.0, read=60.0, write=20.0, pool=8.0)
CHUNK_SIZE = 1100
CHUNK_OVERLAP = 160


def is_postgres() -> bool:
    return engine.dialect.name == "postgresql"


def pgvector_column_available() -> bool:
    if not is_postgres():
        return False
    try:
        columns = inspect(engine).get_columns("document_chunks")
        return "embedding" in {column["name"] for column in columns}
    except Exception:
        return False


def serialize_course(course: Course) -> dict[str, Any]:
    return {
        "id": course.id,
        "name": course.name,
        "description": course.description or "",
        "created_at": format_local_datetime(course.created_at),
        "updated_at": format_local_datetime(course.updated_at),
    }


def serialize_document(document: CourseDocument) -> dict[str, Any]:
    return {
        "id": document.id,
        "course_id": document.course_id,
        "filename": document.filename,
        "status": document.status,
        "error_message": document.error_message or "",
        "page_count": document.page_count or 0,
        "chunk_count": document.chunk_count or 0,
        "created_at": format_local_datetime(document.created_at),
        "updated_at": format_local_datetime(document.updated_at),
    }


def ensure_user_course(db: Session, user_id: int, course_id: int) -> Course | None:
    return db.query(Course).filter(Course.id == course_id, Course.user_id == user_id).first()


def normalize_text(value: str) -> str:
    text_value = re.sub(r"[ \t]+", " ", value or "")
    text_value = re.sub(r"\n{3,}", "\n\n", text_value)
    return text_value.strip()


def preview_text(value: str, limit: int = 180) -> str:
    compact = re.sub(r"\s+", " ", value or "").strip()
    return compact[:limit]


def chunk_text(value: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    text_value = normalize_text(value)
    if not text_value:
        return []

    chunks: list[str] = []
    start = 0
    while start < len(text_value):
        end = min(start + chunk_size, len(text_value))
        chunk = text_value[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(text_value):
            break
        start = max(0, end - overlap)
    return chunks


def extract_pdf_pages(path: Path) -> list[dict[str, Any]]:
    try:
        import fitz  # PyMuPDF
    except ImportError as exc:
        raise RuntimeError("缺少 PyMuPDF 依赖，无法解析 PDF。请安装 requirements.txt。") from exc

    pages: list[dict[str, Any]] = []
    with fitz.open(str(path)) as pdf:
        for index, page in enumerate(pdf, start=1):
            text_value = normalize_text(page.get_text("text") or "")
            pages.append({"page_number": index, "text": text_value})
    return pages


async def embed_text(value: str) -> list[float]:
    base_url = (settings.ollama_base_url or "").strip().rstrip("/")
    if not base_url:
        raise RuntimeError("OLLAMA_BASE_URL 未配置")

    payload = {"model": settings.ollama_embed_model, "prompt": value}
    async with httpx.AsyncClient(timeout=EMBED_TIMEOUT) as client:
        response = await client.post(f"{base_url}/api/embeddings", json=payload)
        response.raise_for_status()
        data = response.json()

    embedding = data.get("embedding")
    if not isinstance(embedding, list):
        raise RuntimeError("Ollama 未返回 embedding")
    return [float(item) for item in embedding]


def vector_literal(values: list[float]) -> str:
    return "[" + ",".join(f"{value:.8f}" for value in values) + "]"


def cosine_similarity(left: list[float], right: list[float]) -> float:
    if not left or not right or len(left) != len(right):
        return 0.0
    dot = sum(a * b for a, b in zip(left, right))
    left_norm = math.sqrt(sum(a * a for a in left))
    right_norm = math.sqrt(sum(b * b for b in right))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return dot / (left_norm * right_norm)


def _write_pg_vector(db: Session, chunk_id: int, embedding: list[float]) -> None:
    if not pgvector_column_available():
        return
    db.execute(
        text("UPDATE document_chunks SET embedding = CAST(:embedding AS vector) WHERE id = :chunk_id"),
        {"embedding": vector_literal(embedding), "chunk_id": chunk_id},
    )


async def process_document(db: Session, document: CourseDocument) -> CourseDocument:
    document.status = "processing"
    document.error_message = ""
    document.updated_at = utc_now()
    db.commit()

    try:
        path = Path(document.stored_path)
        pages = extract_pdf_pages(path)
        document.page_count = len(pages)

        chunks_to_create: list[dict[str, Any]] = []
        for page in pages:
            for chunk in chunk_text(page["text"]):
                chunks_to_create.append({"page_number": page["page_number"], "content": chunk})

        if not chunks_to_create:
            raise RuntimeError("未提取到可用文本。扫描版 PDF 暂不支持 OCR，请上传可复制文本的课件。")

        db.query(DocumentChunk).filter(DocumentChunk.document_id == document.id).delete(synchronize_session=False)
        db.flush()

        for index, item in enumerate(chunks_to_create):
            embedding = await embed_text(item["content"])
            chunk = DocumentChunk(
                user_id=document.user_id,
                course_id=document.course_id,
                document_id=document.id,
                page_number=item["page_number"],
                chunk_index=index,
                content=item["content"],
                content_preview=preview_text(item["content"]),
                embedding_json=json.dumps(embedding),
            )
            db.add(chunk)
            db.flush()
            _write_pg_vector(db, chunk.id, embedding)

        document.chunk_count = len(chunks_to_create)
        document.status = "ready"
        document.updated_at = utc_now()
        db.commit()
        db.refresh(document)
        return document
    except Exception as exc:
        logger.warning("document processing failed: %s", exc)
        document.status = "failed"
        document.error_message = str(exc)
        document.updated_at = utc_now()
        db.commit()
        db.refresh(document)
        return document


def _serialize_source(row: Any) -> dict[str, Any]:
    content = row["content"] if isinstance(row, dict) else row.content
    return {
        "chunk_id": row["chunk_id"] if isinstance(row, dict) else row.chunk_id,
        "document_id": row["document_id"] if isinstance(row, dict) else row.document_id,
        "filename": row["filename"] if isinstance(row, dict) else row.filename,
        "page_number": row["page_number"] if isinstance(row, dict) else row.page_number,
        "score": float(row["score"] if isinstance(row, dict) else row.score),
        "excerpt": preview_text(content, 240),
        "content": content,
    }


def _retrieve_with_json_embeddings(
    db: Session,
    *,
    user_id: int,
    course_id: int,
    query_embedding: list[float],
    top_k: int,
) -> list[dict[str, Any]]:
    rows = (
        db.query(DocumentChunk, CourseDocument.filename)
        .join(CourseDocument, CourseDocument.id == DocumentChunk.document_id)
        .filter(
            DocumentChunk.user_id == user_id,
            DocumentChunk.course_id == course_id,
            CourseDocument.status == "ready",
        )
        .all()
    )

    scored: list[dict[str, Any]] = []
    for chunk, filename in rows:
        try:
            embedding = [float(item) for item in json.loads(chunk.embedding_json or "[]")]
        except (TypeError, ValueError, json.JSONDecodeError):
            embedding = []
        score = cosine_similarity(query_embedding, embedding)
        if score <= 0:
            continue
        scored.append(
            {
                "chunk_id": chunk.id,
                "document_id": chunk.document_id,
                "filename": filename,
                "page_number": chunk.page_number,
                "score": score,
                "content": chunk.content,
            }
        )

    scored.sort(key=lambda item: item["score"], reverse=True)
    return [_serialize_source(item) for item in scored[:top_k]]


async def retrieve_sources(
    db: Session,
    *,
    user_id: int,
    course_id: int,
    question: str,
    top_k: int | None = None,
) -> list[dict[str, Any]]:
    query_embedding = await embed_text(question)
    limit = top_k or settings.retrieval_top_k

    if is_postgres():
        try:
            result = db.execute(
                text(
                    """
                    SELECT
                        c.id AS chunk_id,
                        c.document_id AS document_id,
                        d.filename AS filename,
                        c.page_number AS page_number,
                        c.content AS content,
                        1 - (c.embedding <=> CAST(:embedding AS vector)) AS score
                    FROM document_chunks c
                    JOIN course_documents d ON d.id = c.document_id
                    WHERE c.user_id = :user_id
                      AND c.course_id = :course_id
                      AND d.status = 'ready'
                      AND c.embedding IS NOT NULL
                    ORDER BY c.embedding <=> CAST(:embedding AS vector)
                    LIMIT :limit
                    """
                ),
                {
                    "embedding": vector_literal(query_embedding),
                    "user_id": user_id,
                    "course_id": course_id,
                    "limit": limit,
                },
            )
            return [_serialize_source(dict(row._mapping)) for row in result]
        except Exception as exc:
            logger.warning("pgvector retrieval failed, falling back to JSON embeddings: %s", exc)
            db.rollback()

    return _retrieve_with_json_embeddings(
        db,
        user_id=user_id,
        course_id=course_id,
        query_embedding=query_embedding,
        top_k=limit,
    )


def format_sources_context(sources: list[dict[str, Any]]) -> str:
    blocks = []
    for index, source in enumerate(sources, start=1):
        blocks.append(
            "\n".join(
                [
                    f"[资料 {index}] 文件：{source['filename']}，页码：{source['page_number']}",
                    source["content"],
                ]
            )
        )
    return "\n\n".join(blocks)
