from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)
    mode: Literal["semantic", "hybrid", "fulltext"] = "hybrid"
    file_type: Optional[str] = None
    collection_id: Optional[str] = None
    tags: Optional[list[str]] = None
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None
    min_score: float = Field(0.0, ge=0.0, le=1.0)
    limit: int = Field(15, ge=1, le=50)


class SearchResultItem(BaseModel):
    chunk_id: str
    document_id: str
    document_title: str
    file_type: str
    collection_name: Optional[str] = None
    tags: list[str] = []
    page_number: Optional[int] = None
    score: float
    semantic_score: float
    lexical_score: float
    excerpt: str
    highlighted_excerpt: str
    created_at: datetime


class SearchResponse(BaseModel):
    query: str
    mode: str
    total: int
    results: list[SearchResultItem]


class SearchHistoryItem(BaseModel):
    id: str
    query: str
    search_mode: str
    results_count: int
    created_at: datetime


class GraphNode(BaseModel):
    id: str
    label: str
    entity_type: str
    document_id: Optional[str] = None
    description: Optional[str] = None
    is_ai_generated: bool = False
    connection_count: int = 0


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    relationship_type: str
    confidence: float
    is_ai_generated: bool = False
    evidence: Optional[str] = None


class KnowledgeGraphResponse(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]


class RelatedDocumentItem(BaseModel):
    document_id: str
    title: str
    file_type: str
    similarity_score: float
    shared_topics: list[str] = []
    reason: str
