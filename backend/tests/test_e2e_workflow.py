import io

import pymupdf
from docx import Document as DocxDocument


def _build_pdf(text: str) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    return doc.tobytes()


def _build_docx(text: str) -> bytes:
    doc = DocxDocument()
    doc.add_paragraph(text)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_full_acceptance_criteria_end_to_end(test_db_and_client):
    client, _ = test_db_and_client

    # 1. Register and log in
    reg = client.post(
        "/api/auth/register",
        json={"name": "E2E User", "email": "e2e@mindvault.ai", "password": "VaultPass999!"},
    )
    assert reg.status_code == 201
    login = client.post(
        "/api/auth/login",
        json={"email": "e2e@mindvault.ai", "password": "VaultPass999!"},
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    # 9. Create and manage collections
    col = client.post(
        "/api/collections",
        headers=headers,
        json={"name": "Machine Learning Core", "description": "Core ML papers and notes", "color": "#7c5cff"},
    )
    assert col.status_code == 201
    col_id = col.json()["id"]

    # 2, 3, 4. Upload PDF and DOCX -> extract text -> generate & store embeddings
    pdf_bytes = _build_pdf(
        "Regression Algorithms and Supervised Learning. Linear Regression models continuous targets, "
        "while Logistic Regression solves binary classification problems."
    )
    docx_bytes = _build_docx(
        "Unsupervised Learning includes Clustering with K-Means and Dimensionality Reduction using PCA."
    )
    up = client.post(
        "/api/documents/upload",
        headers=headers,
        files=[
            ("files", ("regression.pdf", pdf_bytes, "application/pdf")),
            ("files", ("unsupervised.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")),
        ],
        data={"collection_id": col_id},
    )
    assert up.status_code == 201
    doc_ids = [d["id"] for d in up.json()]
    assert len(doc_ids) == 2

    # 5. Natural language search
    search = client.post(
        "/api/search/hybrid",
        headers=headers,
        json={"query": "Where did I study regression algorithms?", "mode": "hybrid"},
    )
    assert search.status_code == 200
    assert search.json()["total"] >= 1
    assert search.json()["results"][0]["document_id"] == doc_ids[0]

    # 6 & 7. Ask questions and receive answers with accurate source references
    rag = client.post(
        "/api/ai/chat",
        headers=headers,
        json={"query": "Explain the difference between supervised regression and unsupervised clustering using my notes."},
    )
    assert rag.status_code == 200
    rdata = rag.json()
    assert rdata["grounded"] is True
    assert len(rdata["message"]["citations"]) >= 1

    # 8. Generate summaries and structured notes
    summ = client.post("/api/ai/summarize", headers=headers, json={"document_id": doc_ids[0], "mode": "detailed"})
    assert summ.status_code == 200
    assert len(summ.json()["summary"]) > 10

    notes = client.post("/api/ai/generate-notes", headers=headers, json={"document_id": doc_ids[0]})
    assert notes.status_code == 200
    assert len(notes.json()["sections"]) >= 1

    # 10. Explore knowledge graph
    graph = client.get(f"/api/knowledge/graph?collection_id={col_id}", headers=headers)
    assert graph.status_code == 200
    assert len(graph.json()["nodes"]) >= 2
    assert len(graph.json()["edges"]) >= 1

    # 11. Generate flashcards and quizzes
    cards = client.post("/api/ai/generate-flashcards", headers=headers, json={"document_id": doc_ids[0], "count": 2})
    assert cards.status_code == 201
    assert len(cards.json()) >= 1

    quiz = client.post("/api/ai/generate-quiz", headers=headers, json={"document_id": doc_ids[0], "num_questions": 2})
    assert quiz.status_code == 201
    assert quiz.json()["total_questions"] >= 1

    # 12. View real analytics
    ov = client.get("/api/analytics/overview", headers=headers)
    assert ov.status_code == 200
    assert ov.json()["total_documents"] == 2
    assert ov.json()["indexed_documents"] == 2
    assert ov.json()["total_collections"] == 1

    # 13. Log out and return without losing saved data
    out = client.post("/api/auth/logout", headers=headers)
    assert out.status_code == 200
    assert client.get("/api/documents", headers=headers).status_code == 401

    login2 = client.post(
        "/api/auth/login",
        json={"email": "e2e@mindvault.ai", "password": "VaultPass999!"},
    )
    assert login2.status_code == 200
    headers2 = {"Authorization": f"Bearer {login2.json()['access_token']}"}
    persisted_docs = client.get("/api/documents", headers=headers2)
    assert persisted_docs.status_code == 200
    assert persisted_docs.json()["total"] == 2
