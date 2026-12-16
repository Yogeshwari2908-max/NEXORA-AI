from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.api.routes.documents import serialize_document
from app.database.session import get_db
from app.models.knowledge import Bookmark, Document, DocumentTag
from app.models.user import User
from app.schemas.documents import BookmarkRequest, BookmarkResponse
from app.services.activity_service import log_activity

router = APIRouter(prefix="/api/bookmarks", tags=["Bookmarks"])


@router.post("", response_model=BookmarkResponse, status_code=status.HTTP_201_CREATED)
def add_bookmark(
    payload: BookmarkRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = (
        db.query(Document)
        .options(joinedload(Document.collection), joinedload(Document.document_tags).joinedload(DocumentTag.tag))
        .filter(Document.id == payload.document_id, Document.user_id == current_user.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    existing = (
        db.query(Bookmark)
        .filter(Bookmark.user_id == current_user.id, Bookmark.document_id == doc.id)
        .first()
    )
    if existing:
        if payload.note is not None:
            existing.note = payload.note
            db.commit()
            db.refresh(existing)
        return BookmarkResponse(
            id=existing.id,
            document_id=existing.document_id,
            note=existing.note,
            created_at=existing.created_at,
            document=serialize_document(doc, is_bookmarked=True),
        )

    bm = Bookmark(user_id=current_user.id, document_id=doc.id, note=payload.note)
    db.add(bm)
    log_activity(db, current_user.id, "bookmark_added", "document", doc.id, {"title": doc.title})
    db.commit()
    db.refresh(bm)

    return BookmarkResponse(
        id=bm.id,
        document_id=bm.document_id,
        note=bm.note,
        created_at=bm.created_at,
        document=serialize_document(doc, is_bookmarked=True),
    )


@router.get("", response_model=list[BookmarkResponse])
def list_bookmarks(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    bms = (
        db.query(Bookmark)
        .options(
            joinedload(Bookmark.document).joinedload(Document.collection),
            joinedload(Bookmark.document).joinedload(Document.document_tags).joinedload(DocumentTag.tag),
        )
        .filter(Bookmark.user_id == current_user.id)
        .order_by(Bookmark.created_at.desc())
        .all()
    )
    return [
        BookmarkResponse(
            id=bm.id,
            document_id=bm.document_id,
            note=bm.note,
            created_at=bm.created_at,
            document=serialize_document(bm.document, is_bookmarked=True),
        )
        for bm in bms
        if bm.document is not None
    ]


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_bookmark(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    bm = (
        db.query(Bookmark)
        .filter(Bookmark.user_id == current_user.id, Bookmark.document_id == document_id)
        .first()
    )
    if not bm:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bookmark not found.")
    db.delete(bm)
    db.commit()
