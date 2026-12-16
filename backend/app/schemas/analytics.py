from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel


class TimeSeriesPoint(BaseModel):
    date: str
    documents: int = 0
    chunks: int = 0
    words: int = 0
    queries: int = 0


class CollectionStat(BaseModel):
    id: str
    name: str
    color: str
    document_count: int
    word_count: int


class TopicStat(BaseModel):
    topic: str
    count: int


class DocumentSummaryStat(BaseModel):
    id: str
    title: str
    file_type: str
    processing_status: str
    word_count: int
    access_count: int
    created_at: datetime


class ActivityItem(BaseModel):
    id: str
    action: str
    resource_type: str
    resource_id: Optional[str] = None
    details: dict[str, Any] = {}
    created_at: datetime


class KnowledgeInsight(BaseModel):
    title: str
    description: str
    category: str


class AnalyticsOverviewResponse(BaseModel):
    total_documents: int
    indexed_documents: int
    total_chunks: int
    total_words: int
    total_collections: int
    total_bookmarks: int
    total_flashcards: int
    total_quizzes: int
    total_ai_messages: int
    total_searches: int
    documents_by_type: dict[str, int]
    most_used_collections: list[CollectionStat]
    frequently_searched_topics: list[TopicStat]
    top_concepts: list[TopicStat]
    growth_timeline: list[TimeSeriesPoint]
    most_accessed_documents: list[DocumentSummaryStat]
    recent_documents: list[DocumentSummaryStat]
    insights: list[KnowledgeInsight]


class AnalyticsActivityResponse(BaseModel):
    items: list[ActivityItem]
    total: int
