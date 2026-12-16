from datetime import datetime, timezone
from typing import Optional

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.database.session import SessionLocal, get_db
from app.document_processing.extractor import validate_file_type_and_content
from app.models.knowledge import Bookmark, Collection, Document, DocumentChunk, DocumentTag, Tag
from app.models.user import User
from app.schemas.documents import (
    DocumentChunkResponse,
    DocumentDetailResponse,
    DocumentListResponse,
    DocumentResponse,
    DocumentUpdateRequest,
    TagResponse,
)
from app.services.activity_service import log_activity
from app.services.storage import compute_sha256, get_storage
from app.workers.ingestion import process_document_sync

router = APIRouter(prefix="/api/documents", tags=["Documents"])


def serialize_document(doc: Document, is_bookmarked: bool = False) -> DocumentResponse:
    tags = [
        TagResponse(id=dt.tag.id, name=dt.tag.name, is_ai_suggested=dt.tag.is_ai_suggested)
        for dt in (doc.document_tags or [])
        if dt.tag is not None
    ]
    return DocumentResponse(
        id=doc.id,
        title=doc.title,
        original_filename=doc.original_filename,
        file_type=doc.file_type,
        file_size=doc.file_size,
        file_hash=doc.file_hash,
        processing_status=doc.processing_status,
        error_message=doc.error_message,
        summary=doc.summary,
        word_count=doc.word_count,
        page_count=doc.page_count,
        chunk_count=doc.chunk_count,
        access_count=doc.access_count,
        collection_id=doc.collection_id,
        collection_name=doc.collection.name if doc.collection else None,
        tags=tags,
        is_bookmarked=is_bookmarked,
        metadata_json=doc.metadata_json or {},
        last_accessed_at=doc.last_accessed_at,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
    )


@router.post("/upload", response_model=list[DocumentResponse], status_code=status.HTTP_201_CREATED)
async def upload_documents(
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),
    collection_id: Optional[str] = Form(None),
    title: Optional[str] = Form(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not files:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No files provided.")

    settings = get_settings()
    storage = get_storage()

    if collection_id:
        col = (
            db.query(Collection)
            .filter(Collection.id == collection_id, Collection.user_id == current_user.id)
            .first()
        )
        if not col:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found.")

    created_docs: list[Document] = []
    for idx, upload in enumerate(files):
        filename = upload.filename or f"document_{idx}.txt"
        data = await upload.read()

        if len(data) > settings.max_upload_size_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"File '{filename}' exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB.",
            )

        try:
            file_type = validate_file_type_and_content(filename, data)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

        file_hash = compute_sha256(data)
        existing = (
            db.query(Document)
            .filter(Document.user_id == current_user.id, Document.file_hash == file_hash)
            .first()
        )
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Duplicate file detected: '{filename}' matches existing document '{existing.title}'.",
            )

        storage_path = storage.save(current_user.id, filename, data)
        doc_title = title.strip() if (title and len(files) == 1) else filename

        doc = Document(
            user_id=current_user.id,
            collection_id=collection_id,
            title=doc_title,
            original_filename=filename,
            file_path=storage_path,
            file_type=file_type,
            file_size=len(data),
            file_hash=file_hash,
            processing_status="uploaded",
        )
        db.add(doc)
        db.flush()
        log_activity(
            db,
            current_user.id,
            "document_uploaded",
            "document",
            doc.id,
            {"filename": filename, "file_type": file_type, "file_size": len(data)},
        )
        created_docs.append(doc)

    db.commit()

    # Schedule asynchronous background processing using the bound engine's sessionmaker
    bind = db.get_bind()
    from sqlalchemy.orm import sessionmaker

    bound_factory = sessionmaker(bind=bind, autocommit=False, autoflush=False, expire_on_commit=False)
    for doc in created_docs:
        db.refresh(doc)
        background_tasks.add_task(process_document_sync, doc.id, bound_factory)

    return [serialize_document(d) for d in created_docs]


@router.get("", response_model=DocumentListResponse)
def list_documents(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: Optional[str] = Query(None, alias="status"),
    file_type: Optional[str] = None,
    collection_id: Optional[str] = None,
    tag: Optional[str] = None,
    q: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = (
        db.query(Document)
        .options(
            joinedload(Document.collection),
            joinedload(Document.document_tags).joinedload(DocumentTag.tag),
        )
        .filter(Document.user_id == current_user.id)
    )

    if status_filter:
        query = query.filter(Document.processing_status == status_filter)
    if file_type:
        query = query.filter(Document.file_type == file_type.lower())
    if collection_id:
        query = query.filter(Document.collection_id == collection_id)
    if tag:
        query = query.join(Document.document_tags).join(DocumentTag.tag).filter(Tag.name == tag.lower())
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(or_(Document.title.ilike(like), Document.summary.ilike(like)))

    total = query.count()
    docs = (
        query.order_by(Document.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    bookmarked_ids = {
        bm.document_id
        for bm in db.query(Bookmark.document_id).filter(Bookmark.user_id == current_user.id).all()
    }

    return DocumentListResponse(
        items=[serialize_document(d, is_bookmarked=(d.id in bookmarked_ids)) for d in docs],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{document_id}", response_model=DocumentDetailResponse)
def get_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = (
        db.query(Document)
        .options(
            joinedload(Document.collection),
            joinedload(Document.document_tags).joinedload(DocumentTag.tag),
        )
        .filter(Document.id == document_id, Document.user_id == current_user.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    doc.access_count += 1
    doc.last_accessed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(doc)

    is_bm = (
        db.query(Bookmark)
        .filter(Bookmark.user_id == current_user.id, Bookmark.document_id == doc.id)
        .first()
        is not None
    )
    chunks = (
        db.query(DocumentChunk)
        .filter(DocumentChunk.document_id == doc.id)
        .order_by(DocumentChunk.chunk_index.asc())
        .all()
    )

    base = serialize_document(doc, is_bookmarked=is_bm)
    return DocumentDetailResponse(
        **base.model_dump(),
        extracted_text=doc.extracted_text,
        chunks=[DocumentChunkResponse.model_validate(c) for c in chunks],
    )


@router.put("/{document_id}", response_model=DocumentResponse)
def update_document(
    document_id: str,
    payload: DocumentUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = (
        db.query(Document)
        .options(
            joinedload(Document.collection),
            joinedload(Document.document_tags).joinedload(DocumentTag.tag),
        )
        .filter(Document.id == document_id, Document.user_id == current_user.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    if payload.title is not None:
        doc.title = payload.title.strip()
    if payload.summary is not None:
        doc.summary = payload.summary.strip()
    if payload.collection_id is not None:
        if payload.collection_id == "":
            doc.collection_id = None
        else:
            col = (
                db.query(Collection)
                .filter(Collection.id == payload.collection_id, Collection.user_id == current_user.id)
                .first()
            )
            if not col:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found.")
            doc.collection_id = col.id

    if payload.tags is not None:
        db.query(DocumentTag).filter(DocumentTag.document_id == doc.id).delete()
        db.flush()
        for raw_name in payload.tags:
            tname = raw_name.strip().lower()
            if not tname:
                continue
            tag = db.query(Tag).filter(Tag.user_id == current_user.id, Tag.name == tname).first()
            if not tag:
                tag = Tag(user_id=current_user.id, name=tname, is_ai_suggested=False)
                db.add(tag)
                db.flush()
            db.add(DocumentTag(document_id=doc.id, tag_id=tag.id))

    db.commit()
    db.refresh(doc)
    is_bm = (
        db.query(Bookmark)
        .filter(Bookmark.user_id == current_user.id, Bookmark.document_id == doc.id)
        .first()
        is not None
    )
    return serialize_document(doc, is_bookmarked=is_bm)


@router.post("/{document_id}/retry", response_model=DocumentResponse)
def retry_document_processing(
    document_id: str,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = (
        db.query(Document)
        .options(
            joinedload(Document.collection),
            joinedload(Document.document_tags).joinedload(DocumentTag.tag),
        )
        .filter(Document.id == document_id, Document.user_id == current_user.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    doc.processing_status = "uploaded"
    doc.error_message = None
    db.commit()
    db.refresh(doc)

    from sqlalchemy.orm import sessionmaker

    bound_factory = sessionmaker(bind=db.get_bind(), autocommit=False, autoflush=False, expire_on_commit=False)
    background_tasks.add_task(process_document_sync, doc.id, bound_factory)
    return serialize_document(doc)


@router.get("/{document_id}/download")
def download_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.user_id == current_user.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    storage = get_storage()
    if not storage.exists(doc.file_path):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stored file not found.")

    content = storage.read(doc.file_path)
    return Response(
        content=content,
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{doc.original_filename}"'},
    )


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.user_id == current_user.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    storage = get_storage()
    try:
        storage.delete(doc.file_path)
    except Exception:
        pass

    log_activity(db, current_user.id, "document_deleted", "document", doc.id, {"title": doc.title})
    db.delete(doc)
    db.commit()
