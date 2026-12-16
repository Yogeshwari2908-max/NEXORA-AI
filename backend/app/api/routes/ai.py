import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.ai.llm_client import llm_client
from app.ai.rag import (
    RAG_SYSTEM_PROMPT,
    _build_extractive_answer,
    _generate_follow_ups,
    answer_with_rag,
    build_rag_prompt,
    retrieve_for_rag,
)
from app.ai.study_tools import (
    compare_two_documents,
    generate_document_summary,
    generate_flashcards_from_doc,
    generate_quiz_from_doc,
    generate_structured_notes,
)
from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.assistant import Conversation, Flashcard, Message, Quiz
from app.models.knowledge import Document
from app.models.user import User
from app.schemas.ai import (
    ChatMessageResponse,
    ChatRequest,
    ChatResponse,
    Citation,
    CompareDocumentsRequest,
    CompareDocumentsResponse,
    ConversationDetail,
    ConversationSummary,
    FlashcardResponse,
    FlashcardUpdateRequest,
    GenerateFlashcardsRequest,
    GenerateNotesRequest,
    GenerateNotesResponse,
    GenerateQuizRequest,
    QuizQuestion,
    QuizResponse,
    QuizResultDetail,
    QuizSubmitRequest,
    QuizSubmitResponse,
    SummarizeRequest,
    SummarizeResponse,
)
from app.services.activity_service import log_activity

router = APIRouter(prefix="/api/ai", tags=["AI Assistant & Study Tools"])


def _get_or_create_conversation(db: Session, user_id: str, conversation_id: str | None, first_query: str) -> Conversation:
    if conversation_id:
        conv = (
            db.query(Conversation)
            .filter(Conversation.id == conversation_id, Conversation.user_id == user_id)
            .first()
        )
        if not conv:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
        return conv

    title = first_query.strip()[:60]
    if len(first_query.strip()) > 60:
        title += "..."
    conv = Conversation(user_id=user_id, title=title or "Knowledge Session")
    db.add(conv)
    db.flush()
    return conv


@router.post("/chat", response_model=ChatResponse)
async def chat_with_knowledge(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = _get_or_create_conversation(db, current_user.id, payload.conversation_id, payload.query)
    history = [(m.role, m.content) for m in conv.messages]

    user_msg = Message(conversation_id=conv.id, role="user", content=payload.query, citations_json=[])
    db.add(user_msg)
    db.flush()

    rag_result = await answer_with_rag(
        db=db,
        user_id=current_user.id,
        query=payload.query,
        collection_id=payload.collection_id,
        document_ids=payload.document_ids,
        top_k=payload.top_k,
        history=history,
    )

    citations_dicts = [c.model_dump() for c in rag_result["citations"]]
    assistant_msg = Message(
        conversation_id=conv.id,
        role="assistant",
        content=rag_result["answer"],
        citations_json=citations_dicts,
    )
    db.add(assistant_msg)
    conv.updated_at = datetime.now(timezone.utc)
    log_activity(db, current_user.id, "ai_chat", "conversation", conv.id, {"query": payload.query[:120]})
    db.commit()
    db.refresh(assistant_msg)

    return ChatResponse(
        conversation_id=conv.id,
        conversation_title=conv.title,
        message=ChatMessageResponse(
            id=assistant_msg.id,
            role=assistant_msg.role,
            content=assistant_msg.content,
            citations=rag_result["citations"],
            created_at=assistant_msg.created_at,
        ),
        follow_up_questions=rag_result["follow_up_questions"],
        grounded=rag_result["grounded"],
    )


@router.post("/chat/stream")
async def stream_chat_with_knowledge(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = _get_or_create_conversation(db, current_user.id, payload.conversation_id, payload.query)
    history = [(m.role, m.content) for m in conv.messages]

    user_msg = Message(conversation_id=conv.id, role="user", content=payload.query, citations_json=[])
    db.add(user_msg)
    db.commit()

    indexed_count = (
        db.query(Document)
        .filter(Document.user_id == current_user.id, Document.processing_status == "indexed")
        .count()
    )
    sources, citations = (
        retrieve_for_rag(
            db,
            current_user.id,
            payload.query,
            collection_id=payload.collection_id,
            document_ids=payload.document_ids,
            top_k=payload.top_k,
        )
        if indexed_count > 0
        else ([], [])
    )

    async def event_stream():
        full_tokens: list[str] = []
        grounded = True

        if indexed_count == 0 or not sources:
            grounded = False
            msg_text = (
                "Your knowledge library does not currently have any indexed documents."
                if indexed_count == 0
                else "Your knowledge library does not contain sufficient information to answer this question accurately."
            )
            full_tokens.append(msg_text)
            yield f"data: {json.dumps({'type': 'token', 'token': msg_text})}\n\n"
        else:
            if llm_client.is_configured:
                prompt = build_rag_prompt(payload.query, sources, history)
                async for tok in llm_client.stream_generate(RAG_SYSTEM_PROMPT, prompt, temperature=0.15):
                    full_tokens.append(tok)
                    yield f"data: {json.dumps({'type': 'token', 'token': tok})}\n\n"

            if not full_tokens:
                fallback_text = _build_extractive_answer(payload.query, sources)
                for chunk in fallback_text.split(" "):
                    piece = chunk + " "
                    full_tokens.append(piece)
                    yield f"data: {json.dumps({'type': 'token', 'token': piece})}\n\n"

        final_content = "".join(full_tokens).strip()
        citations_dicts = [c.model_dump() for c in citations]
        assistant_msg = Message(
            conversation_id=conv.id,
            role="assistant",
            content=final_content,
            citations_json=citations_dicts,
        )
        db.add(assistant_msg)
        conv.updated_at = datetime.now(timezone.utc)
        log_activity(db, current_user.id, "ai_chat", "conversation", conv.id, {"query": payload.query[:120]})
        db.commit()
        db.refresh(assistant_msg)

        done_payload = {
            "type": "done",
            "conversation_id": conv.id,
            "conversation_title": conv.title,
            "message_id": assistant_msg.id,
            "citations": citations_dicts,
            "follow_up_questions": _generate_follow_ups(payload.query, sources) if grounded else [],
            "grounded": grounded,
        }
        yield f"data: {json.dumps(done_payload)}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.get("/conversations", response_model=list[ConversationSummary])
def list_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    convs = (
        db.query(Conversation)
        .filter(Conversation.user_id == current_user.id)
        .order_by(Conversation.updated_at.desc())
        .all()
    )
    return [
        ConversationSummary(
            id=c.id,
            title=c.title,
            message_count=len(c.messages),
            created_at=c.created_at,
            updated_at=c.updated_at,
        )
        for c in convs
    ]


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
def get_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.user_id == current_user.id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    return ConversationDetail(
        id=conv.id,
        title=conv.title,
        messages=[
            ChatMessageResponse(
                id=m.id,
                role=m.role,
                content=m.content,
                citations=[Citation(**c) for c in (m.citations_json or [])],
                created_at=m.created_at,
            )
            for m in conv.messages
        ],
        created_at=conv.created_at,
        updated_at=conv.updated_at,
    )


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.user_id == current_user.id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    db.delete(conv)
    db.commit()


def _get_owned_indexed_doc(db: Session, user_id: str, doc_id: str) -> Document:
    doc = db.query(Document).filter(Document.id == doc_id, Document.user_id == user_id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    if doc.processing_status != "indexed" or not doc.extracted_text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Document '{doc.title}' is not yet indexed (status: {doc.processing_status}).",
        )
    return doc


@router.post("/summarize", response_model=SummarizeResponse)
async def summarize_document(
    payload: SummarizeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = _get_owned_indexed_doc(db, current_user.id, payload.document_id)
    summary, takeaways = await generate_document_summary(doc, mode=payload.mode)
    log_activity(db, current_user.id, "ai_summarize", "document", doc.id, {"mode": payload.mode})
    db.commit()
    return SummarizeResponse(
        document_id=doc.id,
        document_title=doc.title,
        mode=payload.mode,
        summary=summary,
        key_takeaways=takeaways,
    )


@router.post("/generate-notes", response_model=GenerateNotesResponse)
async def generate_notes(
    payload: GenerateNotesRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = _get_owned_indexed_doc(db, current_user.id, payload.document_id)
    notes = await generate_structured_notes(doc, focus_topic=payload.focus_topic)
    log_activity(db, current_user.id, "ai_notes", "document", doc.id)
    db.commit()
    return GenerateNotesResponse(
        document_id=doc.id,
        document_title=doc.title,
        sections=notes["sections"],
        definitions=notes["definitions"],
        highlighted_concepts=notes["highlighted_concepts"],
    )


@router.post("/generate-flashcards", response_model=list[FlashcardResponse], status_code=status.HTTP_201_CREATED)
async def generate_flashcards(
    payload: GenerateFlashcardsRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = _get_owned_indexed_doc(db, current_user.id, payload.document_id)
    raw_cards = await generate_flashcards_from_doc(doc, count=payload.count)
    deck = payload.deck_name or doc.title[:100]

    saved: list[Flashcard] = []
    for c in raw_cards:
        fc = Flashcard(
            user_id=current_user.id,
            document_id=doc.id,
            deck_name=deck,
            question=c["question"],
            answer=c["answer"],
            difficulty=c["difficulty"],
        )
        db.add(fc)
        saved.append(fc)

    log_activity(db, current_user.id, "ai_flashcards", "document", doc.id, {"count": len(saved)})
    db.commit()
    for fc in saved:
        db.refresh(fc)

    return [
        FlashcardResponse(
            id=fc.id,
            document_id=fc.document_id,
            document_title=doc.title,
            deck_name=fc.deck_name,
            question=fc.question,
            answer=fc.answer,
            difficulty=fc.difficulty,
            review_count=fc.review_count,
            mastery_score=fc.mastery_score,
            created_at=fc.created_at,
        )
        for fc in saved
    ]


@router.get("/flashcards", response_model=list[FlashcardResponse])
def list_flashcards(
    document_id: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Flashcard).filter(Flashcard.user_id == current_user.id)
    if document_id:
        query = query.filter(Flashcard.document_id == document_id)
    cards = query.order_by(Flashcard.created_at.desc()).all()
    doc_titles = {
        d.id: d.title
        for d in db.query(Document.id, Document.title).filter(Document.user_id == current_user.id).all()
    }
    return [
        FlashcardResponse(
            id=fc.id,
            document_id=fc.document_id,
            document_title=doc_titles.get(fc.document_id),
            deck_name=fc.deck_name,
            question=fc.question,
            answer=fc.answer,
            difficulty=fc.difficulty,
            review_count=fc.review_count,
            mastery_score=fc.mastery_score,
            created_at=fc.created_at,
        )
        for fc in cards
    ]


@router.put("/flashcards/{flashcard_id}", response_model=FlashcardResponse)
def update_flashcard(
    flashcard_id: str,
    payload: FlashcardUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    fc = (
        db.query(Flashcard)
        .filter(Flashcard.id == flashcard_id, Flashcard.user_id == current_user.id)
        .first()
    )
    if not fc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Flashcard not found.")

    if payload.question is not None:
        fc.question = payload.question.strip()
    if payload.answer is not None:
        fc.answer = payload.answer.strip()
    if payload.difficulty is not None:
        fc.difficulty = payload.difficulty
    if payload.deck_name is not None:
        fc.deck_name = payload.deck_name.strip()
    if payload.mastery_score is not None:
        fc.mastery_score = payload.mastery_score
    if payload.increment_review:
        fc.review_count += 1

    db.commit()
    db.refresh(fc)
    doc = db.query(Document).filter(Document.id == fc.document_id).first()
    return FlashcardResponse(
        id=fc.id,
        document_id=fc.document_id,
        document_title=doc.title if doc else None,
        deck_name=fc.deck_name,
        question=fc.question,
        answer=fc.answer,
        difficulty=fc.difficulty,
        review_count=fc.review_count,
        mastery_score=fc.mastery_score,
        created_at=fc.created_at,
    )


@router.delete("/flashcards/{flashcard_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_flashcard(
    flashcard_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    fc = (
        db.query(Flashcard)
        .filter(Flashcard.id == flashcard_id, Flashcard.user_id == current_user.id)
        .first()
    )
    if not fc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Flashcard not found.")
    db.delete(fc)
    db.commit()


@router.post("/generate-quiz", response_model=QuizResponse, status_code=status.HTTP_201_CREATED)
async def generate_quiz(
    payload: GenerateQuizRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = _get_owned_indexed_doc(db, current_user.id, payload.document_id)
    questions = await generate_quiz_from_doc(
        doc,
        num_questions=payload.num_questions,
        include_short_answer=payload.include_short_answer,
    )
    quiz = Quiz(
        user_id=current_user.id,
        document_id=doc.id,
        title=f"Quiz: {doc.title[:160]}",
        questions_json=[q.model_dump() for q in questions],
        total_questions=len(questions),
    )
    db.add(quiz)
    log_activity(db, current_user.id, "ai_quiz_generated", "document", doc.id, {"questions": len(questions)})
    db.commit()
    db.refresh(quiz)

    return QuizResponse(
        id=quiz.id,
        document_id=quiz.document_id,
        title=quiz.title,
        questions=questions,
        score=quiz.score,
        total_questions=quiz.total_questions,
        completed_at=quiz.completed_at,
        created_at=quiz.created_at,
    )


@router.get("/quizzes", response_model=list[QuizResponse])
def list_quizzes(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    quizzes = (
        db.query(Quiz)
        .filter(Quiz.user_id == current_user.id)
        .order_by(Quiz.created_at.desc())
        .all()
    )
    return [
        QuizResponse(
            id=q.id,
            document_id=q.document_id,
            title=q.title,
            questions=[QuizQuestion(**item) for item in (q.questions_json or [])],
            score=q.score,
            total_questions=q.total_questions,
            completed_at=q.completed_at,
            created_at=q.created_at,
        )
        for q in quizzes
    ]


@router.post("/quizzes/{quiz_id}/submit", response_model=QuizSubmitResponse)
def submit_quiz(
    quiz_id: str,
    payload: QuizSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    quiz = db.query(Quiz).filter(Quiz.id == quiz_id, Quiz.user_id == current_user.id).first()
    if not quiz:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quiz not found.")

    questions = [QuizQuestion(**item) for item in (quiz.questions_json or [])]
    results: list[QuizResultDetail] = []
    correct_count = 0

    for q in questions:
        user_ans = (payload.answers.get(q.id) or "").strip()
        if q.question_type == "mcq":
            is_correct = user_ans.lower() == q.correct_answer.strip().lower()
        else:
            # Token overlap grading for short-answer responses
            expected_tokens = {w for w in q.correct_answer.lower().split() if len(w) > 3}
            user_tokens = {w for w in user_ans.lower().split() if len(w) > 3}
            overlap = len(expected_tokens & user_tokens) / max(len(expected_tokens), 1)
            is_correct = overlap >= 0.35 or (len(user_ans) >= 8 and user_ans.lower() in q.correct_answer.lower())

        if is_correct:
            correct_count += 1
        results.append(
            QuizResultDetail(
                question_id=q.id,
                user_answer=user_ans,
                correct_answer=q.correct_answer,
                is_correct=is_correct,
                explanation=q.explanation,
            )
        )

    score = round((correct_count / max(len(questions), 1)) * 100.0, 1)
    quiz.score = score
    quiz.completed_at = datetime.now(timezone.utc)
    log_activity(db, current_user.id, "quiz_completed", "quiz", quiz.id, {"score": score})
    db.commit()

    return QuizSubmitResponse(
        quiz_id=quiz.id,
        score=score,
        correct_count=correct_count,
        total_questions=len(questions),
        results=results,
    )


@router.post("/compare", response_model=CompareDocumentsResponse)
async def compare_documents(
    payload: CompareDocumentsRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.document_a_id == payload.document_b_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please select two distinct documents to compare.",
        )

    doc_a = _get_owned_indexed_doc(db, current_user.id, payload.document_a_id)
    doc_b = _get_owned_indexed_doc(db, current_user.id, payload.document_b_id)

    comparison = await compare_two_documents(doc_a, doc_b)
    log_activity(
        db,
        current_user.id,
        "ai_compare",
        "document",
        doc_a.id,
        {"compared_with": doc_b.id},
    )
    db.commit()

    return CompareDocumentsResponse(
        document_a_id=doc_a.id,
        document_a_title=doc_a.title,
        document_b_id=doc_b.id,
        document_b_title=doc_b.title,
        **comparison,
    )
