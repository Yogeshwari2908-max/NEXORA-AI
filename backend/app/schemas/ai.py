from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class Citation(BaseModel):
    document_id: str
    document_title: str
    chunk_id: str
    page_number: Optional[int] = None
    score: float
    excerpt: str


class ChatRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=4000)
    conversation_id: Optional[str] = None
    collection_id: Optional[str] = None
    document_ids: Optional[list[str]] = None
    top_k: int = Field(6, ge=1, le=20)


class ChatMessageResponse(BaseModel):
    id: str
    role: str
    content: str
    citations: list[Citation] = []
    created_at: datetime


class ChatResponse(BaseModel):
    conversation_id: str
    conversation_title: str
    message: ChatMessageResponse
    follow_up_questions: list[str] = []
    grounded: bool = True


class ConversationSummary(BaseModel):
    id: str
    title: str
    message_count: int = 0
    created_at: datetime
    updated_at: datetime


class ConversationDetail(BaseModel):
    id: str
    title: str
    messages: list[ChatMessageResponse] = []
    created_at: datetime
    updated_at: datetime


class SummarizeRequest(BaseModel):
    document_id: str
    mode: Literal["short", "detailed", "takeaways"] = "detailed"


class SummarizeResponse(BaseModel):
    document_id: str
    document_title: str
    mode: str
    summary: str
    key_takeaways: list[str] = []


class GenerateNotesRequest(BaseModel):
    document_id: str
    focus_topic: Optional[str] = None


class NotesSection(BaseModel):
    heading: str
    bullets: list[str]


class DefinitionItem(BaseModel):
    term: str
    definition: str


class GenerateNotesResponse(BaseModel):
    document_id: str
    document_title: str
    sections: list[NotesSection]
    definitions: list[DefinitionItem]
    highlighted_concepts: list[str]


class GenerateFlashcardsRequest(BaseModel):
    document_id: str
    count: int = Field(6, ge=1, le=25)
    deck_name: Optional[str] = None


class FlashcardUpdateRequest(BaseModel):
    question: Optional[str] = Field(None, min_length=1)
    answer: Optional[str] = Field(None, min_length=1)
    difficulty: Optional[Literal["easy", "medium", "hard"]] = None
    deck_name: Optional[str] = None
    mastery_score: Optional[float] = Field(None, ge=0.0, le=1.0)
    increment_review: bool = False


class FlashcardResponse(BaseModel):
    id: str
    document_id: str
    document_title: Optional[str] = None
    deck_name: str
    question: str
    answer: str
    difficulty: str
    review_count: int
    mastery_score: float
    created_at: datetime


class GenerateQuizRequest(BaseModel):
    document_id: str
    num_questions: int = Field(5, ge=1, le=20)
    include_short_answer: bool = True


class QuizQuestion(BaseModel):
    id: str
    question_type: Literal["mcq", "short_answer"]
    question: str
    options: list[str] = []
    correct_answer: str
    explanation: str
    source_excerpt: Optional[str] = None


class QuizResponse(BaseModel):
    id: str
    document_id: Optional[str] = None
    title: str
    questions: list[QuizQuestion]
    score: Optional[float] = None
    total_questions: int
    completed_at: Optional[datetime] = None
    created_at: datetime


class QuizSubmitRequest(BaseModel):
    answers: dict[str, str]


class QuizResultDetail(BaseModel):
    question_id: str
    user_answer: str
    correct_answer: str
    is_correct: bool
    explanation: str


class QuizSubmitResponse(BaseModel):
    quiz_id: str
    score: float
    correct_count: int
    total_questions: int
    results: list[QuizResultDetail]


class CompareDocumentsRequest(BaseModel):
    document_a_id: str
    document_b_id: str


class CompareDocumentsResponse(BaseModel):
    document_a_id: str
    document_a_title: str
    document_b_id: str
    document_b_title: str
    semantic_similarity: float
    shared_concepts: list[str]
    similarities: list[str]
    differences: list[str]
    potential_conflicts: list[str]
    synthesis: str
