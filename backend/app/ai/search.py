import re
from datetime import datetime
from typing import Optional

import numpy as np
from sqlalchemy import text as sql_text
from sqlalchemy.orm import Session, joinedload

from app.ai.embeddings import embed_query
from app.models.assistant import SearchHistory
from app.models.knowledge import Document, DocumentChunk, DocumentTag, Tag
from app.schemas.knowledge import SearchRequest, SearchResponse, SearchResultItem

SYNONYM_MAP: dict[str, list[str]] = {
    "sales": ["revenue", "demand", "orders"],
    "predict": ["forecast", "forecasting", "prediction", "estimate", "estimation"],
    "forecast": ["predict", "prediction", "projection", "time-series", "timeseries"],
    "future": ["upcoming", "projected", "forecast"],
    "neural": ["deep learning", "perceptron", "mlp", "cnn", "rnn"],
    "fast": ["latency", "performance", "throughput", "speed"],
    "auth": ["authentication", "login", "jwt", "session", "password"],
}


def _expand_query_terms(query: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9\-]+", query.lower())
    expanded = list(dict.fromkeys(tokens))
    for tok in tokens:
        for syn in SYNONYM_MAP.get(tok, []):
            for part in syn.split():
                if part not in expanded:
                    expanded.append(part)
    return expanded


def _lexical_score(query: str, chunk_text: str) -> float:
    q_terms = _expand_query_terms(query)
    if not q_terms:
        return 0.0
    lower_text = chunk_text.lower()
    text_tokens = set(re.findall(r"[a-z0-9\-]+", lower_text))
    if not text_tokens:
        return 0.0

    matched = 0.0
    for term in q_terms:
        if term in text_tokens:
            matched += 1.0
        elif len(term) >= 4 and any(t.startswith(term[:4]) for t in text_tokens):
            matched += 0.55

    phrase_bonus = 0.25 if query.lower().strip() in lower_text else 0.0
    coverage = matched / max(len(q_terms), 1)
    return min(1.0, coverage + phrase_bonus)


def highlight_passage(excerpt: str, query: str) -> str:
    terms = [t for t in _expand_query_terms(query) if len(t) >= 3]
    if not terms:
        return excerpt
    pattern = re.compile(r"\b(" + "|".join(re.escape(t) for t in terms[:12]) + r")\b", re.IGNORECASE)
    return pattern.sub(r"<mark>\1</mark>", excerpt)


def make_excerpt(chunk_text: str, query: str, max_len: int = 340) -> str:
    if len(chunk_text) <= max_len:
        return chunk_text
    terms = _expand_query_terms(query)
    lower = chunk_text.lower()
    first_pos = len(chunk_text)
    for t in terms:
        idx = lower.find(t)
        if idx != -1 and idx < first_pos:
            first_pos = idx
    if first_pos == len(chunk_text):
        return chunk_text[:max_len].rsplit(" ", 1)[0] + "..."
    start = max(0, first_pos - 80)
    end = min(len(chunk_text), start + max_len)
    snippet = chunk_text[start:end].strip()
    if start > 0:
        snippet = "..." + snippet
    if end < len(chunk_text):
        snippet = snippet + "..."
    return snippet


def run_search(
    db: Session,
    user_id: str,
    req: SearchRequest,
    record_history: bool = True,
) -> SearchResponse:
    """Execute semantic, full-text, or hybrid search scoped strictly to the authenticated user."""
    query_vec = embed_query(req.query) if req.mode in {"semantic", "hybrid"} else None

    doc_query = (
        db.query(Document)
        .options(joinedload(Document.collection), joinedload(Document.document_tags).joinedload(DocumentTag.tag))
        .filter(Document.user_id == user_id, Document.processing_status == "indexed")
    )

    if req.file_type:
        doc_query = doc_query.filter(Document.file_type == req.file_type.lower())
    if req.collection_id:
        doc_query = doc_query.filter(Document.collection_id == req.collection_id)
    if req.date_from:
        doc_query = doc_query.filter(Document.created_at >= req.date_from)
    if req.date_to:
        doc_query = doc_query.filter(Document.created_at <= req.date_to)
    if req.tags:
        wanted = {t.lower() for t in req.tags}
        doc_query = doc_query.join(Document.document_tags).join(DocumentTag.tag).filter(Tag.name.in_(wanted))

    docs = doc_query.all()
    if not docs:
        if record_history:
            db.add(SearchHistory(user_id=user_id, query=req.query, search_mode=req.mode, results_count=0))
            db.commit()
        return SearchResponse(query=req.query, mode=req.mode, total=0, results=[])

    doc_map = {d.id: d for d in docs}
    doc_ids = list(doc_map.keys())

    is_pg = db.bind is not None and db.bind.dialect.name == "postgresql"
    scored_items: list[tuple[DocumentChunk, float, float, float]] = []

    if is_pg and query_vec is not None:
        # Native pgvector + PostgreSQL full-text search
        vec_str = "[" + ",".join(f"{x:.6f}" for x in query_vec) + "]"
        sql = sql_text(
            """
            SELECT id,
                   1.0 - (embedding <=> CAST(:qvec AS vector)) AS sem_score,
                   ts_rank_cd(to_tsvector('english', chunk_text), plainto_tsquery('english', :qtext)) AS fts_score
            FROM document_chunks
            WHERE user_id = :uid AND document_id = ANY(:doc_ids)
            ORDER BY (
                CASE WHEN :mode = 'semantic' THEN (1.0 - (embedding <=> CAST(:qvec AS vector)))
                     WHEN :mode = 'fulltext' THEN ts_rank_cd(to_tsvector('english', chunk_text), plainto_tsquery('english', :qtext))
                     ELSE 0.68 * (1.0 - (embedding <=> CAST(:qvec AS vector))) + 0.32 * LEAST(1.0, ts_rank_cd(to_tsvector('english', chunk_text), plainto_tsquery('english', :qtext)))
                END
            ) DESC
            LIMIT :lim
            """
        )
        rows = db.execute(
            sql,
            {"qvec": vec_str, "qtext": req.query, "uid": user_id, "doc_ids": doc_ids, "mode": req.mode, "lim": req.limit * 3},
        ).fetchall()
        chunk_ids = [r[0] for r in rows]
        chunk_map = {
            c.id: c
            for c in db.query(DocumentChunk).filter(DocumentChunk.id.in_(chunk_ids)).all()
        }
        for cid, sem, fts in rows:
            chunk = chunk_map.get(cid)
            if not chunk:
                continue
            sem_f = max(0.0, float(sem or 0.0))
            fts_f = min(1.0, max(0.0, float(fts or 0.0)))
            lex_f = max(fts_f, _lexical_score(req.query, chunk.chunk_text))
            if req.mode == "semantic":
                final = sem_f
            elif req.mode == "fulltext":
                final = lex_f
            else:
                final = 0.68 * sem_f + 0.32 * lex_f
            scored_items.append((chunk, final, sem_f, lex_f))
    else:
        chunks = (
            db.query(DocumentChunk)
            .filter(DocumentChunk.user_id == user_id, DocumentChunk.document_id.in_(doc_ids))
            .all()
        )
        q_arr = np.asarray(query_vec, dtype=np.float32) if query_vec is not None else None
        for chunk in chunks:
            sem_f = 0.0
            if q_arr is not None and chunk.embedding:
                c_arr = np.asarray(chunk.embedding, dtype=np.float32)
                denom = float(np.linalg.norm(q_arr) * np.linalg.norm(c_arr))
                if denom > 0:
                    sem_f = max(0.0, float(np.dot(q_arr, c_arr) / denom))
            lex_f = _lexical_score(req.query, chunk.chunk_text)
            if req.mode == "semantic":
                final = sem_f
            elif req.mode == "fulltext":
                final = lex_f
            else:
                final = 0.65 * sem_f + 0.35 * lex_f
            scored_items.append((chunk, final, sem_f, lex_f))

    scored_items.sort(key=lambda x: x[1], reverse=True)

    results: list[SearchResultItem] = []
    for chunk, score, sem_f, lex_f in scored_items:
        if score < req.min_score:
            continue
        if req.mode == "fulltext" and lex_f <= 0.0:
            continue
        doc = doc_map.get(chunk.document_id)
        if not doc:
            continue
        excerpt = make_excerpt(chunk.chunk_text, req.query)
        results.append(
            SearchResultItem(
                chunk_id=chunk.id,
                document_id=doc.id,
                document_title=doc.title,
                file_type=doc.file_type,
                collection_name=doc.collection.name if doc.collection else None,
                tags=[dt.tag.name for dt in doc.document_tags if dt.tag],
                page_number=chunk.page_number,
                score=round(score, 4),
                semantic_score=round(sem_f, 4),
                lexical_score=round(lex_f, 4),
                excerpt=excerpt,
                highlighted_excerpt=highlight_passage(excerpt, req.query),
                created_at=doc.created_at,
            )
        )
        if len(results) >= req.limit:
            break

    if record_history:
        db.add(
            SearchHistory(
                user_id=user_id,
                query=req.query,
                search_mode=req.mode,
                results_count=len(results),
            )
        )
        db.commit()

    return SearchResponse(
        query=req.query,
        mode=req.mode,
        total=len(results),
        results=results,
    )
