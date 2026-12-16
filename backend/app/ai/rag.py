import re
from typing import Optional

import numpy as np
from sqlalchemy.orm import Session

from app.ai.embeddings import embed_query, embed_texts
from app.ai.llm_client import llm_client
from app.ai.nlp import split_sentences
from app.ai.search import run_search
from app.models.knowledge import Document
from app.schemas.ai import Citation
from app.schemas.knowledge import SearchRequest, SearchResultItem

RAG_SYSTEM_PROMPT = """You are MindVault AI, a rigorous personal knowledge assistant.
Answer the user's question ONLY using the provided retrieved knowledge excerpts.
Rules:
1. Ground every factual statement in the retrieved sources using inline citations like [Source 1], [Source 2].
2. Explicitly distinguish directly retrieved information from any brief synthesis or interpretation.
3. Never fabricate document names, page numbers, statistics, or source references.
4. If the retrieved context is insufficient to answer part or all of the question, state that clearly."""


def _rerank_results(query: str, items: list[SearchResultItem], top_k: int) -> list[SearchResultItem]:
    if len(items) <= 1:
        return items[:top_k]

    q_tokens = set(re.findall(r"[a-z0-9]{3,}", query.lower()))
    reranked: list[tuple[float, SearchResultItem]] = []
    for item in items:
        excerpt_tokens = set(re.findall(r"[a-z0-9]{3,}", item.excerpt.lower()))
        overlap = len(q_tokens & excerpt_tokens) / max(len(q_tokens), 1) if q_tokens else 0.0
        combined = 0.72 * item.score + 0.28 * overlap
        reranked.append((combined, item))

    reranked.sort(key=lambda x: x[0], reverse=True)
    return [item for _, item in reranked[:top_k]]


def _build_extractive_answer(query: str, sources: list[SearchResultItem]) -> str:
    """Synthesize a strictly grounded answer from retrieved chunks without an external LLM key."""
    q_vec = np.asarray(embed_query(query), dtype=np.float32)
    bullet_lines: list[str] = []
    used_sentences: set[str] = set()

    for idx, src in enumerate(sources[:5], start=1):
        sentences = split_sentences(src.excerpt) or [src.excerpt.strip()]
        if len(sentences) > 1:
            s_vecs = np.asarray(embed_texts(sentences), dtype=np.float32)
            sims = s_vecs @ q_vec
            best_pos = int(np.argmax(sims))
            chosen = sentences[best_pos]
        else:
            chosen = sentences[0]

        norm_key = chosen.lower()[:80]
        if norm_key in used_sentences:
            continue
        used_sentences.add(norm_key)
        page_label = f" (p. {src.page_number})" if src.page_number else ""
        bullet_lines.append(f"- **From {src.document_title}{page_label} [Source {idx}]:** {chosen}")

    summary_block = "\n".join(bullet_lines)
    return (
        "### Directly Retrieved Information\n"
        f"{summary_block}\n\n"
        "### Synthesis Note\n"
        "These passages were retrieved directly from your indexed knowledge library using semantic and lexical matching. "
        "Configure `LLM_API_KEY` in the backend environment to enable full conversational LLM synthesis over these sources."
    )


def _generate_follow_ups(query: str, sources: list[SearchResultItem]) -> list[str]:
    titles = list(dict.fromkeys(s.document_title for s in sources[:3]))
    follow_ups = []
    if titles:
        follow_ups.append(f"Summarize the key takeaways from {titles[0]}.")
    if len(titles) >= 2:
        follow_ups.append(f"Compare {titles[0]} and {titles[1]}.")
    follow_ups.append(f"Generate flashcards based on {titles[0] if titles else 'these sources'}.")
    return follow_ups[:3]


def retrieve_for_rag(
    db: Session,
    user_id: str,
    query: str,
    collection_id: Optional[str] = None,
    document_ids: Optional[list[str]] = None,
    top_k: int = 6,
) -> tuple[list[SearchResultItem], list[Citation]]:
    search_resp = run_search(
        db,
        user_id,
        SearchRequest(
            query=query,
            mode="hybrid",
            collection_id=collection_id,
            limit=max(top_k * 3, 12),
        ),
        record_history=False,
    )

    candidates = search_resp.results
    if document_ids:
        allowed = set(document_ids)
        candidates = [c for c in candidates if c.document_id in allowed]

    ranked = _rerank_results(query, candidates, top_k=top_k)

    # Filter out completely irrelevant noise
    relevant = [r for r in ranked if r.score >= 0.14 or r.lexical_score >= 0.15]
    citations = [
        Citation(
            document_id=r.document_id,
            document_title=r.document_title,
            chunk_id=r.chunk_id,
            page_number=r.page_number,
            score=r.score,
            excerpt=r.excerpt,
        )
        for r in relevant
    ]
    return relevant, citations


def build_rag_prompt(query: str, sources: list[SearchResultItem], history: list[tuple[str, str]]) -> str:
    context_blocks = []
    for idx, src in enumerate(sources, start=1):
        page_str = f", Page {src.page_number}" if src.page_number else ""
        context_blocks.append(
            f"[Source {idx}] Document: {src.document_title}{page_str} (Relevance: {src.score:.2f})\n{src.excerpt}"
        )
    context_str = "\n\n".join(context_blocks)

    history_str = ""
    if history:
        recent = history[-4:]
        history_str = "\nRecent Conversation:\n" + "\n".join(
            f"{role.upper()}: {content[:400]}" for role, content in recent
        )

    return f"Retrieved Knowledge Context:\n{context_str}{history_str}\n\nUser Question: {query}"


async def answer_with_rag(
    db: Session,
    user_id: str,
    query: str,
    collection_id: Optional[str] = None,
    document_ids: Optional[list[str]] = None,
    top_k: int = 6,
    history: Optional[list[tuple[str, str]]] = None,
) -> dict:
    # Check if user has any indexed documents at all
    indexed_count = (
        db.query(Document)
        .filter(Document.user_id == user_id, Document.processing_status == "indexed")
        .count()
    )
    if indexed_count == 0:
        return {
            "answer": (
                "Your knowledge library does not currently have any indexed documents. "
                "Upload PDFs, DOCX files, Markdown notes, or images in the Documents page so I can answer using your materials."
            ),
            "citations": [],
            "follow_up_questions": [],
            "grounded": False,
        }

    sources, citations = retrieve_for_rag(
        db=db,
        user_id=user_id,
        query=query,
        collection_id=collection_id,
        document_ids=document_ids,
        top_k=top_k,
    )

    if not sources:
        return {
            "answer": (
                "Your knowledge library does not contain sufficient information to answer this question accurately. "
                "No uploaded documents matched the concepts in your query with adequate confidence."
            ),
            "citations": [],
            "follow_up_questions": [],
            "grounded": False,
        }

    prompt = build_rag_prompt(query, sources, history or [])
    llm_answer = await llm_client.generate(RAG_SYSTEM_PROMPT, prompt, temperature=0.15, max_tokens=1200)
    answer = llm_answer if llm_answer else _build_extractive_answer(query, sources)

    return {
        "answer": answer,
        "citations": citations,
        "follow_up_questions": _generate_follow_ups(query, sources),
        "grounded": True,
    }
