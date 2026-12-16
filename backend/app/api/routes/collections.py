from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.knowledge import Collection, Document
from app.models.user import User
from app.schemas.documents import CollectionCreate, CollectionResponse, CollectionUpdate
from app.services.activity_service import log_activity

router = APIRouter(prefix="/api/collections", tags=["Collections"])


def _to_response(col: Collection, doc_count: int) -> CollectionResponse:
    return CollectionResponse(
        id=col.id,
        name=col.name,
        description=col.description,
        color=col.color,
        document_count=doc_count,
        created_at=col.created_at,
        updated_at=col.updated_at,
    )


@router.post("", response_model=CollectionResponse, status_code=status.HTTP_201_CREATED)
def create_collection(
    payload: CollectionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    name = payload.name.strip()
    existing = (
        db.query(Collection)
        .filter(Collection.user_id == current_user.id, Collection.name == name)
        .first()
    )
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Collection with this name already exists.")

    col = Collection(
        user_id=current_user.id,
        name=name,
        description=payload.description,
        color=payload.color,
    )
    db.add(col)
    db.flush()
    log_activity(db, current_user.id, "collection_created", "collection", col.id, {"name": col.name})
    db.commit()
    db.refresh(col)
    return _to_response(col, 0)


@router.get("", response_model=list[CollectionResponse])
def list_collections(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    counts = dict(
        db.query(Document.collection_id, func.count(Document.id))
        .filter(Document.user_id == current_user.id, Document.collection_id.isnot(None))
        .group_by(Document.collection_id)
        .all()
    )
    cols = (
        db.query(Collection)
        .filter(Collection.user_id == current_user.id)
        .order_by(Collection.created_at.desc())
        .all()
    )
    return [_to_response(c, int(counts.get(c.id, 0))) for c in cols]


@router.put("/{collection_id}", response_model=CollectionResponse)
def update_collection(
    collection_id: str,
    payload: CollectionUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    col = (
        db.query(Collection)
        .filter(Collection.id == collection_id, Collection.user_id == current_user.id)
        .first()
    )
    if not col:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found.")

    if payload.name is not None:
        new_name = payload.name.strip()
        dup = (
            db.query(Collection)
            .filter(
                Collection.user_id == current_user.id,
                Collection.name == new_name,
                Collection.id != col.id,
            )
            .first()
        )
        if dup:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Another collection already has that name.")
        col.name = new_name
    if payload.description is not None:
        col.description = payload.description
    if payload.color is not None:
        col.color = payload.color

    db.commit()
    db.refresh(col)
    doc_count = (
        db.query(Document)
        .filter(Document.user_id == current_user.id, Document.collection_id == col.id)
        .count()
    )
    return _to_response(col, doc_count)


@router.delete("/{collection_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_collection(
    collection_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    col = (
        db.query(Collection)
        .filter(Collection.id == collection_id, Collection.user_id == current_user.id)
        .first()
    )
    if not col:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found.")

    db.delete(col)
    db.commit()
