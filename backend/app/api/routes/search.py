from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.ai.search import run_search
from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.assistant import SearchHistory
from app.models.user import User
from app.schemas.knowledge import SearchHistoryItem, SearchRequest, SearchResponse
from app.services.activity_service import log_activity

router = APIRouter(prefix="/api/search", tags=["Search"])


@router.post("/semantic", response_model=SearchResponse)
def semantic_search(
    payload: SearchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    forced = payload.model_copy(update={"mode": "semantic"})
    resp = run_search(db, current_user.id, forced, record_history=True)
    log_activity(db, current_user.id, "search_executed", "search", details={"query": payload.query, "mode": "semantic"})
    db.commit()
    return resp


@router.post("/hybrid", response_model=SearchResponse)
def hybrid_search(
    payload: SearchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    resp = run_search(db, current_user.id, payload, record_history=True)
    log_activity(db, current_user.id, "search_executed", "search", details={"query": payload.query, "mode": payload.mode})
    db.commit()
    return resp


@router.get("/history", response_model=list[SearchHistoryItem])
def get_search_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(SearchHistory)
        .filter(SearchHistory.user_id == current_user.id)
        .order_by(SearchHistory.created_at.desc())
        .limit(30)
        .all()
    )
    return [
        SearchHistoryItem(
            id=r.id,
            query=r.query,
            search_mode=r.search_mode,
            results_count=r.results_count,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.delete("/history", status_code=status.HTTP_204_NO_CONTENT)
def clear_search_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.query(SearchHistory).filter(SearchHistory.user_id == current_user.id).delete()
    db.commit()
