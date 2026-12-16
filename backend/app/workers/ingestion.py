import logging

from sqlalchemy.orm import Session, sessionmaker

from app.ai.embeddings import embed_texts
from app.ai.nlp import extract_keywords_and_concepts, extractive_summary, suggest_title
from app.core.config import get_settings
from app.database.session import SessionLocal
from app.document_processing.chunker import chunk_pages
from app.document_processing.extractor import extract_document
from app.models.knowledge import Document, DocumentChunk, DocumentTag, Tag
from app.services.activity_service import log_activity
from app.services.knowledge_graph_service import build_graph_for_document
from app.services.storage import get_storage

logger = logging.getLogger(__name__)


def process_document_sync(document_id: str, session_factory: sessionmaker = SessionLocal) -> None:
    """Run the full ingestion pipeline: extract -> clean -> chunk -> embed -> index -> organize."""
    settings = get_settings()
    storage = get_storage()
    db: Session = session_factory()
    try:
        doc = db.query(Document).filter(Document.id == document_id).first()
        if not doc:
            return

        doc.processing_status = "processing"
        doc.error_message = None
        db.commit()

        raw_bytes = storage.read(doc.file_path)
        extraction = extract_document(doc.file_type, raw_bytes, doc.original_filename)

        if not extraction.full_text:
            raise ValueError(
                "No readable text could be extracted from this file. "
                "If this is an image or scanned PDF, verify the text is legible."
            )

        chunks = chunk_pages(
            extraction.pages,
            chunk_size=settings.CHUNK_SIZE,
            chunk_overlap=settings.CHUNK_OVERLAP,
        )
        if not chunks:
            raise ValueError("Document produced zero indexable chunks.")

        chunk_texts = [c.text for c in chunks]
        embeddings = embed_texts(chunk_texts)
        if len(embeddings) != len(chunks):
            raise RuntimeError("Embedding count mismatch during document indexing.")

        # Clear any prior chunks (in case of retry)
        db.query(DocumentChunk).filter(DocumentChunk.document_id == doc.id).delete()
        db.flush()

        for chunk, emb in zip(chunks, embeddings):
            db.add(
                DocumentChunk(
                    document_id=doc.id,
                    user_id=doc.user_id,
                    chunk_text=chunk.text,
                    chunk_index=chunk.chunk_index,
                    page_number=chunk.page_number,
                    token_count=chunk.token_count,
                    embedding=emb,
                    metadata_json={"file_type": doc.file_type},
                )
            )

        nlp_info = extract_keywords_and_concepts(extraction.full_text, top_k=10)
        summary = extractive_summary(extraction.full_text, num_sentences=4)

        if doc.title == doc.original_filename:
            doc.title = suggest_title(
                doc.original_filename,
                extraction.full_text,
                extraction.metadata.get("title_hint"),
            )

        doc.extracted_text = extraction.full_text
        doc.summary = summary
        doc.word_count = extraction.word_count
        doc.page_count = extraction.page_count
        doc.chunk_count = len(chunks)
        doc.metadata_json = {
            **extraction.metadata,
            "keywords": nlp_info["keywords"],
            "concepts": nlp_info["concepts"],
            "topics": nlp_info["topics"],
            "suggested_collection": nlp_info["topics"][0] if nlp_info["topics"] else "General Knowledge",
        }

        # Attach AI-suggested tags if not already present
        for tag_name in nlp_info["suggested_tags"]:
            tag = (
                db.query(Tag)
                .filter(Tag.user_id == doc.user_id, Tag.name == tag_name)
                .first()
            )
            if not tag:
                tag = Tag(user_id=doc.user_id, name=tag_name, is_ai_suggested=True)
                db.add(tag)
                db.flush()
            existing_link = (
                db.query(DocumentTag)
                .filter(DocumentTag.document_id == doc.id, DocumentTag.tag_id == tag.id)
                .first()
            )
            if not existing_link:
                db.add(DocumentTag(document_id=doc.id, tag_id=tag.id))

        # Populate Knowledge Graph
        build_graph_for_document(
            db=db,
            doc=doc,
            topics=nlp_info["topics"],
            concepts=nlp_info["concepts"],
            keywords=nlp_info["keywords"],
            chunk_texts=chunk_texts,
        )

        # Only mark indexed after everything above succeeded and is ready to commit
        doc.processing_status = "indexed"
        log_activity(
            db,
            user_id=doc.user_id,
            action="document_indexed",
            resource_type="document",
            resource_id=doc.id,
            details={"title": doc.title, "chunks": len(chunks), "words": extraction.word_count},
        )
        db.commit()
        logger.info("Indexed document %s (%s chunks)", doc.id, len(chunks))

    except Exception as exc:
        logger.exception("Failed processing document %s: %s", document_id, exc)
        db.rollback()
        doc = db.query(Document).filter(Document.id == document_id).first()
        if doc:
            doc.processing_status = "failed"
            doc.error_message = str(exc)[:500]
            log_activity(
                db,
                user_id=doc.user_id,
                action="document_failed",
                resource_type="document",
                resource_id=doc.id,
                details={"title": doc.title, "error": str(exc)[:200]},
            )
            db.commit()
    finally:
        db.close()
