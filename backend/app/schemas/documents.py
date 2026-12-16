from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class CollectionCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    description: Optional[str] = Field(None, max_length=1000)
    color: str = Field("#6366f1", max_length=32)


class CollectionUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=120)
    description: Optional[str] = Field(None, max_length=1000)
    color: Optional[str] = Field(None, max_length=32)


class CollectionResponse(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    color: str
    document_count: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TagResponse(BaseModel):
    id: str
    name: str
    is_ai_suggested: bool = False

    model_config = {"from_attributes": True}


class DocumentUpdateRequest(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    summary: Optional[str] = None
    collection_id: Optional[str] = None
    tags: Optional[list[str]] = None


class DocumentChunkResponse(BaseModel):
    id: str
    chunk_index: int
    page_number: Optional[int] = None
    token_count: int
    chunk_text: str

    model_config = {"from_attributes": True}


class DocumentResponse(BaseModel):
    id: str
    title: str
    original_filename: str
    file_type: str
    file_size: int
    file_hash: str
    processing_status: str
    error_message: Optional[str] = None
    summary: Optional[str] = None
    word_count: int
    page_count: int
    chunk_count: int
    access_count: int
    collection_id: Optional[str] = None
    collection_name: Optional[str] = None
    tags: list[TagResponse] = []
    is_bookmarked: bool = False
    metadata_json: dict[str, Any] = {}
    last_accessed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class DocumentDetailResponse(DocumentResponse):
    extracted_text: Optional[str] = None
    chunks: list[DocumentChunkResponse] = []


class DocumentListResponse(BaseModel):
    items: list[DocumentResponse]
    total: int
    page: int
    page_size: int


class BookmarkRequest(BaseModel):
    document_id: str
    note: Optional[str] = Field(None, max_length=1000)


class BookmarkResponse(BaseModel):
    id: str
    document_id: str
    note: Optional[str] = None
    created_at: datetime
    document: DocumentResponse
