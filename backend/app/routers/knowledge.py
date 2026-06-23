from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import get_current_user
from ..models import Course, CourseDocument, DocumentChunk, User
from ..services.knowledge_service import ensure_user_course, process_document, serialize_course, serialize_document
from ..time_utils import utc_now
from ..utils import err, ok

router = APIRouter(tags=["knowledge"])


class CourseIn(BaseModel):
    name: str
    description: str = ""


def _safe_filename(filename: str) -> str:
    value = Path(filename or "document.pdf").name
    return value or "document.pdf"


@router.get("/courses")
def list_courses(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    courses = (
        db.query(Course)
        .filter(Course.user_id == user.id)
        .order_by(Course.updated_at.desc(), Course.id.desc())
        .all()
    )
    return ok([serialize_course(course) for course in courses])


@router.post("/courses")
def create_course(payload: CourseIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    name = payload.name.strip()
    if not name:
        return err(1002, "课程名称不能为空")

    existing = db.query(Course).filter(Course.user_id == user.id, Course.name == name).first()
    if existing:
        return ok(serialize_course(existing), "课程已存在")

    now = utc_now()
    course = Course(user_id=user.id, name=name, description=payload.description.strip(), created_at=now, updated_at=now)
    db.add(course)
    db.commit()
    db.refresh(course)
    return ok(serialize_course(course), "课程已创建")


@router.get("/documents")
def list_documents(course_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not ensure_user_course(db, user.id, course_id):
        return err(1002, "课程不存在")

    documents = (
        db.query(CourseDocument)
        .filter(CourseDocument.user_id == user.id, CourseDocument.course_id == course_id)
        .order_by(CourseDocument.created_at.desc(), CourseDocument.id.desc())
        .all()
    )
    return ok([serialize_document(document) for document in documents])


@router.get("/documents/{document_id}/status")
def document_status(document_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    document = db.query(CourseDocument).filter(CourseDocument.id == document_id, CourseDocument.user_id == user.id).first()
    if not document:
        return err(1002, "资料不存在")
    return ok(serialize_document(document))


@router.post("/documents/upload")
async def upload_document(
    course_id: int = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    course = ensure_user_course(db, user.id, course_id)
    if not course:
        return err(1002, "课程不存在")

    filename = _safe_filename(file.filename or "")
    if not filename.lower().endswith(".pdf"):
        return err(1002, "只支持上传 PDF 文件")

    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{user.id}_{course_id}_{uuid4().hex}.pdf"
    stored_path = upload_dir / stored_name

    max_bytes = settings.max_upload_mb * 1024 * 1024
    total = 0
    try:
        with stored_path.open("wb") as output:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_bytes:
                    output.close()
                    stored_path.unlink(missing_ok=True)
                    return err(1002, f"文件不能超过 {settings.max_upload_mb}MB")
                output.write(chunk)
    finally:
        await file.close()

    now = utc_now()
    document = CourseDocument(
        user_id=user.id,
        course_id=course_id,
        filename=filename,
        stored_path=str(stored_path),
        content_type=file.content_type or "application/pdf",
        status="processing",
        created_at=now,
        updated_at=now,
    )
    db.add(document)
    course.updated_at = now
    db.commit()
    db.refresh(document)

    document = await process_document(db, document)
    return ok(serialize_document(document), "资料已上传")


@router.delete("/documents/{document_id}")
def delete_document(document_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    document = db.query(CourseDocument).filter(CourseDocument.id == document_id, CourseDocument.user_id == user.id).first()
    if not document:
        return err(1002, "资料不存在")

    stored_path = Path(document.stored_path) if document.stored_path else None
    db.query(DocumentChunk).filter(DocumentChunk.document_id == document.id, DocumentChunk.user_id == user.id).delete(
        synchronize_session=False
    )
    db.delete(document)
    db.commit()

    if stored_path and stored_path.exists() and stored_path.is_file():
        try:
            stored_path.unlink()
        except OSError:
            pass

    return ok({}, "资料已删除")
