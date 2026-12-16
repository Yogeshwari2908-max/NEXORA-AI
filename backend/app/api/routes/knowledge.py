from collections import Counter
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.ai.embeddings import cosine_similarity, embed_texts
from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.knowledge import Document, KnowledgeEntity, KnowledgeRelationship
from app.models.user import User
from app.schemas.knowledge import GraphEdge, GraphNode, KnowledgeGraphResponse, RelatedDocumentItem

router = APIRouter(prefix="/api/knowledge", tags=["Knowledge Graph"])


@router.get("/graph", response_model=KnowledgeGraphResponse)
def get_knowledge_graph(
    collection_id: Optional[str] = Query(None),
    entity_type: Optional[str] = Query(None),
    q: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rel_query = db.query(KnowledgeRelationship).filter(KnowledgeRelationship.user_id == current_user.id)

    if collection_id:
        col_doc_ids = [
            d.id
            for d in db.query(Document.id)
            .filter(Document.user_id == current_user.id, Document.collection_id == collection_id)
            .all()
        ]
        if not col_doc_ids:
            return KnowledgeGraphResponse(nodes=[], edges=[])
        rel_query = rel_query.filter(KnowledgeRelationship.document_id.in_(col_doc_ids))

    rels = rel_query.all()
    entities = db.query(KnowledgeEntity).filter(KnowledgeEntity.user_id == current_user.id).all()
    entity_map = {e.id: e for e in entities}

    if collection_id:
        allowed_ids = set()
        for r in rels:
            allowed_ids.add(r.source_entity_id)
            allowed_ids.add(r.target_entity_id)
        entities = [e for e in entities if e.id in allowed_ids]

    if entity_type:
        entities = [e for e in entities if e.entity_type == entity_type]

    if q:
        needle = q.strip().lower()
        matching_ids = {e.id for e in entities if needle in e.name.lower()}
        # Include 1-hop neighbors of matching nodes
        neighbor_ids = set(matching_ids)
        for r in rels:
            if r.source_entity_id in matching_ids:
                neighbor_ids.add(r.target_entity_id)
            if r.target_entity_id in matching_ids:
                neighbor_ids.add(r.source_entity_id)
        entities = [e for e in entity_map.values() if e.id in neighbor_ids]

    active_ids = {e.id for e in entities}
    filtered_rels = [
        r for r in rels if r.source_entity_id in active_ids and r.target_entity_id in active_ids
    ]

    degree_counts: Counter[str] = Counter()
    for r in filtered_rels:
        degree_counts[r.source_entity_id] += 1
        degree_counts[r.target_entity_id] += 1

    nodes = [
        GraphNode(
            id=e.id,
            label=e.name,
            entity_type=e.entity_type,
            document_id=e.document_id,
            description=e.description,
            is_ai_generated=e.is_ai_generated,
            connection_count=degree_counts.get(e.id, 0),
        )
        for e in entities
    ]

    edges = [
        GraphEdge(
            id=r.id,
            source=r.source_entity_id,
            target=r.target_entity_id,
            relationship_type=r.relationship_type,
            confidence=r.confidence,
            is_ai_generated=r.is_ai_generated,
            evidence=r.evidence,
        )
        for r in filtered_rels
    ]
    return KnowledgeGraphResponse(nodes=nodes, edges=edges)


@router.get("/related/{document_id}", response_model=list[RelatedDocumentItem])
def get_related_documents(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target = (
        db.query(Document)
        .filter(Document.id == document_id, Document.user_id == current_user.id)
        .first()
    )
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    others = (
        db.query(Document)
        .filter(
            Document.user_id == current_user.id,
            Document.id != target.id,
            Document.processing_status == "indexed",
        )
        .all()
    )
    if not others:
        return []

    target_topics = set((target.metadata_json or {}).get("topics", []) + (target.metadata_json or {}).get("concepts", []))
    texts = [target.summary or (target.extracted_text or "")[:1500] or target.title] + [
        o.summary or (o.extracted_text or "")[:1500] or o.title for o in others
    ]
    vecs = embed_texts(texts)
    target_vec = vecs[0]

    items: list[RelatedDocumentItem] = []
    for idx, other in enumerate(others, start=1):
        sim = max(0.0, cosine_similarity(target_vec, vecs[idx]))
        other_topics = set((other.metadata_json or {}).get("topics", []) + (other.metadata_json or {}).get("concepts", []))
        shared = sorted(list(target_topics & other_topics))
        combined = min(1.0, sim + 0.08 * len(shared))
        reason = (
            f"Shares concepts ({', '.join(shared[:3])})"
            if shared
            else f"Semantic content similarity ({sim:.2f})"
        )
        items.append(
            RelatedDocumentItem(
                document_id=other.id,
                title=other.title,
                file_type=other.file_type,
                similarity_score=round(combined, 4),
                shared_topics=shared[:5],
                reason=reason,
            )
        )

    items.sort(key=lambda x: x.similarity_score, reverse=True)
    return items[:6]
