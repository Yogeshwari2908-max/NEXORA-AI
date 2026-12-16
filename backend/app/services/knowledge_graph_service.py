from sqlalchemy.orm import Session

from app.models.knowledge import Document, KnowledgeEntity, KnowledgeRelationship


def _get_or_create_entity(
    db: Session,
    user_id: str,
    name: str,
    entity_type: str,
    is_ai_generated: bool,
    document_id: str | None = None,
    description: str | None = None,
) -> KnowledgeEntity:
    clean_name = name.strip()[:155]
    existing = (
        db.query(KnowledgeEntity)
        .filter(
            KnowledgeEntity.user_id == user_id,
            KnowledgeEntity.name == clean_name,
            KnowledgeEntity.entity_type == entity_type,
        )
        .first()
    )
    if existing:
        return existing

    entity = KnowledgeEntity(
        user_id=user_id,
        name=clean_name,
        entity_type=entity_type,
        description=description,
        is_ai_generated=is_ai_generated,
        document_id=document_id if entity_type == "document" else None,
    )
    db.add(entity)
    db.flush()
    return entity


def _upsert_relationship(
    db: Session,
    user_id: str,
    source_id: str,
    target_id: str,
    document_id: str,
    relationship_type: str,
    confidence: float,
    is_ai_generated: bool,
    evidence: str | None = None,
) -> None:
    if source_id == target_id:
        return
    existing = (
        db.query(KnowledgeRelationship)
        .filter(
            KnowledgeRelationship.user_id == user_id,
            KnowledgeRelationship.source_entity_id == source_id,
            KnowledgeRelationship.target_entity_id == target_id,
            KnowledgeRelationship.relationship_type == relationship_type,
            KnowledgeRelationship.document_id == document_id,
        )
        .first()
    )
    if existing:
        return
    db.add(
        KnowledgeRelationship(
            user_id=user_id,
            source_entity_id=source_id,
            target_entity_id=target_id,
            document_id=document_id,
            relationship_type=relationship_type,
            confidence=round(min(max(confidence, 0.1), 1.0), 3),
            is_ai_generated=is_ai_generated,
            evidence=evidence[:300] if evidence else None,
        )
    )


def build_graph_for_document(
    db: Session,
    doc: Document,
    topics: list[str],
    concepts: list[str],
    keywords: list[str],
    chunk_texts: list[str],
) -> None:
    """Create grounded Knowledge Graph entities and relationships for a newly indexed document."""
    # Clear old relationships directly tied to this document (e.g. on retry)
    db.query(KnowledgeRelationship).filter(KnowledgeRelationship.document_id == doc.id).delete()
    db.query(KnowledgeEntity).filter(
        KnowledgeEntity.user_id == doc.user_id,
        KnowledgeEntity.document_id == doc.id,
        KnowledgeEntity.entity_type == "document",
    ).delete()
    db.flush()

    doc_entity = _get_or_create_entity(
        db,
        user_id=doc.user_id,
        name=doc.title,
        entity_type="document",
        is_ai_generated=False,
        document_id=doc.id,
        description=doc.summary,
    )

    topic_entities: list[KnowledgeEntity] = []
    for topic in topics[:4]:
        te = _get_or_create_entity(
            db,
            user_id=doc.user_id,
            name=topic,
            entity_type="topic",
            is_ai_generated=False,
        )
        topic_entities.append(te)
        _upsert_relationship(
            db,
            user_id=doc.user_id,
            source_id=doc_entity.id,
            target_id=te.id,
            document_id=doc.id,
            relationship_type="COVERS_TOPIC",
            confidence=0.95,
            is_ai_generated=False,
            evidence=f"Topic identified in '{doc.title}'",
        )

    concept_entities: list[KnowledgeEntity] = []
    for concept in concepts[:8]:
        evidence_chunk = next((c for c in chunk_texts if concept.lower() in c.lower()), None)
        if not evidence_chunk:
            continue
        ce = _get_or_create_entity(
            db,
            user_id=doc.user_id,
            name=concept,
            entity_type="concept",
            is_ai_generated=False,
        )
        concept_entities.append(ce)
        _upsert_relationship(
            db,
            user_id=doc.user_id,
            source_id=doc_entity.id,
            target_id=ce.id,
            document_id=doc.id,
            relationship_type="MENTIONS_CONCEPT",
            confidence=0.92,
            is_ai_generated=False,
            evidence=evidence_chunk[:240],
        )

        # Link concept to matching topic if co-occurring or topically aligned
        if topic_entities:
            _upsert_relationship(
                db,
                user_id=doc.user_id,
                source_id=topic_entities[0].id,
                target_id=ce.id,
                document_id=doc.id,
                relationship_type="INCLUDES",
                confidence=0.72,
                is_ai_generated=True,
                evidence=f"AI-suggested grouping within '{doc.title}'",
            )

    # Link co-occurring concepts within the same chunk (marked AI-suggested)
    for i in range(len(concept_entities)):
        for j in range(i + 1, len(concept_entities)):
            c1, c2 = concept_entities[i], concept_entities[j]
            shared = next(
                (t for t in chunk_texts if c1.name.lower() in t.lower() and c2.name.lower() in t.lower()),
                None,
            )
            if shared:
                _upsert_relationship(
                    db,
                    user_id=doc.user_id,
                    source_id=c1.id,
                    target_id=c2.id,
                    document_id=doc.id,
                    relationship_type="RELATED_TO",
                    confidence=0.68,
                    is_ai_generated=True,
                    evidence=shared[:240],
                )

    for kw in keywords[:5]:
        evidence_chunk = next((c for c in chunk_texts if kw.lower() in c.lower()), None)
        if not evidence_chunk:
            continue
        ke = _get_or_create_entity(
            db,
            user_id=doc.user_id,
            name=kw,
            entity_type="keyword",
            is_ai_generated=False,
        )
        _upsert_relationship(
            db,
            user_id=doc.user_id,
            source_id=doc_entity.id,
            target_id=ke.id,
            document_id=doc.id,
            relationship_type="HAS_KEYWORD",
            confidence=0.88,
            is_ai_generated=False,
            evidence=evidence_chunk[:200],
        )
