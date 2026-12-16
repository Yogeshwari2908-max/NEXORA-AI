from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.assistant import ActivityLog, Conversation, Flashcard, Message, Quiz, SearchHistory
from app.models.knowledge import Bookmark, Collection, Document, DocumentChunk, KnowledgeEntity
from app.models.user import User
from app.schemas.analytics import (
    ActivityItem,
    AnalyticsActivityResponse,
    AnalyticsOverviewResponse,
    CollectionStat,
    DocumentSummaryStat,
    KnowledgeInsight,
    TimeSeriesPoint,
    TopicStat,
)

router = APIRouter(prefix="/api/analytics", tags=["Analytics"])


@router.get("/overview", response_model=AnalyticsOverviewResponse)
def get_analytics_overview(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    docs = db.query(Document).filter(Document.user_id == current_user.id).all()
    collections = db.query(Collection).filter(Collection.user_id == current_user.id).all()
    total_chunks = db.query(DocumentChunk).filter(DocumentChunk.user_id == current_user.id).count()
    total_bookmarks = db.query(Bookmark).filter(Bookmark.user_id == current_user.id).count()
    total_flashcards = db.query(Flashcard).filter(Flashcard.user_id == current_user.id).count()
    total_quizzes = db.query(Quiz).filter(Quiz.user_id == current_user.id).count()

    conv_ids = [c.id for c in db.query(Conversation.id).filter(Conversation.user_id == current_user.id).all()]
    total_ai_messages = (
        db.query(Message).filter(Message.conversation_id.in_(conv_ids)).count() if conv_ids else 0
    )

    searches = db.query(SearchHistory).filter(SearchHistory.user_id == current_user.id).all()
    entities = db.query(KnowledgeEntity).filter(KnowledgeEntity.user_id == current_user.id).all()

    indexed_docs = [d for d in docs if d.processing_status == "indexed"]
    total_words = sum(d.word_count for d in docs)

    by_type: Counter[str] = Counter(d.file_type for d in docs)

    col_doc_counts: Counter[str] = Counter()
    col_word_counts: Counter[str] = Counter()
    for d in docs:
        if d.collection_id:
            col_doc_counts[d.collection_id] += 1
            col_word_counts[d.collection_id] += d.word_count

    most_used_collections = sorted(
        [
            CollectionStat(
                id=c.id,
                name=c.name,
                color=c.color,
                document_count=col_doc_counts.get(c.id, 0),
                word_count=col_word_counts.get(c.id, 0),
            )
            for c in collections
        ],
        key=lambda x: (x.document_count, x.word_count),
        reverse=True,
    )[:8]

    search_counts = Counter(s.query.strip().lower() for s in searches if s.query.strip())
    frequently_searched = [
        TopicStat(topic=q, count=cnt) for q, cnt in search_counts.most_common(8)
    ]

    topic_counter: Counter[str] = Counter()
    for d in indexed_docs:
        meta = d.metadata_json or {}
        for t in meta.get("topics", []) + meta.get("concepts", [])[:3]:
            topic_counter[t] += 1
    if not topic_counter and entities:
        for e in entities:
            if e.entity_type in {"topic", "concept"}:
                topic_counter[e.name] += 1

    top_concepts = [TopicStat(topic=t, count=c) for t, c in topic_counter.most_common(8)]

    # Build real 14-day timeline from database timestamps
    today = datetime.now(timezone.utc).date()
    day_buckets: dict[str, dict[str, int]] = {}
    for offset in range(13, -1, -1):
        day_str = (today - timedelta(days=offset)).isoformat()
        day_buckets[day_str] = {"documents": 0, "chunks": 0, "words": 0, "queries": 0}

    for d in docs:
        d_day = d.created_at.date().isoformat()
        if d_day in day_buckets:
            day_buckets[d_day]["documents"] += 1
            day_buckets[d_day]["chunks"] += d.chunk_count
            day_buckets[d_day]["words"] += d.word_count

    for s in searches:
        s_day = s.created_at.date().isoformat()
        if s_day in day_buckets:
            day_buckets[s_day]["queries"] += 1

    growth_timeline = [
        TimeSeriesPoint(date=day, **vals) for day, vals in day_buckets.items()
    ]

    most_accessed = [
        DocumentSummaryStat(
            id=d.id,
            title=d.title,
            file_type=d.file_type,
            processing_status=d.processing_status,
            word_count=d.word_count,
            access_count=d.access_count,
            created_at=d.created_at,
        )
        for d in sorted(docs, key=lambda x: (x.access_count, x.word_count), reverse=True)[:5]
    ]

    recent_docs = [
        DocumentSummaryStat(
            id=d.id,
            title=d.title,
            file_type=d.file_type,
            processing_status=d.processing_status,
            word_count=d.word_count,
            access_count=d.access_count,
            created_at=d.created_at,
        )
        for d in sorted(docs, key=lambda x: x.created_at, reverse=True)[:5]
    ]

    # Real data-driven knowledge insights
    insights: list[KnowledgeInsight] = []
    if not docs:
        insights.append(
            KnowledgeInsight(
                title="Build Your Second Brain",
                description="Upload your first PDF, DOCX, Markdown note, or image to start indexing concepts and generating insights.",
                category="getting_started",
            )
        )
    else:
        if top_concepts:
            insights.append(
                KnowledgeInsight(
                    title=f"Core Focus: {top_concepts[0].topic}",
                    description=f"'{top_concepts[0].topic}' appears across {top_concepts[0].count} indexed document(s) in your vault.",
                    category="topic_focus",
                )
            )
        unorganized = sum(1 for d in docs if d.collection_id is None)
        if unorganized > 0:
            insights.append(
                KnowledgeInsight(
                    title=f"{unorganized} Uncategorized Document(s)",
                    description="Assign uncategorized documents to collections to keep your knowledge graph cleanly scoped.",
                    category="organization",
                )
            )
        if len(indexed_docs) >= 2:
            insights.append(
                KnowledgeInsight(
                    title="Cross-Document Synthesis Ready",
                    description=f"You have {len(indexed_docs)} indexed documents ({total_chunks} chunks). Use Document Comparison or AI Assistant to connect ideas.",
                    category="connections",
                )
            )

    return AnalyticsOverviewResponse(
        total_documents=len(docs),
        indexed_documents=len(indexed_docs),
        total_chunks=total_chunks,
        total_words=total_words,
        total_collections=len(collections),
        total_bookmarks=total_bookmarks,
        total_flashcards=total_flashcards,
        total_quizzes=total_quizzes,
        total_ai_messages=total_ai_messages,
        total_searches=len(searches),
        documents_by_type=dict(by_type),
        most_used_collections=most_used_collections,
        frequently_searched_topics=frequently_searched,
        top_concepts=top_concepts,
        growth_timeline=growth_timeline,
        most_accessed_documents=most_accessed,
        recent_documents=recent_docs,
        insights=insights,
    )


@router.get("/activity", response_model=AnalyticsActivityResponse)
def get_analytics_activity(
    limit: int = Query(25, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(ActivityLog).filter(ActivityLog.user_id == current_user.id)
    total = query.count()
    logs = query.order_by(ActivityLog.created_at.desc()).limit(limit).all()
    return AnalyticsActivityResponse(
        items=[
            ActivityItem(
                id=a.id,
                action=a.action,
                resource_type=a.resource_type,
                resource_id=a.resource_id,
                details=a.details_json or {},
                created_at=a.created_at,
            )
            for a in logs
        ],
        total=total,
    )
