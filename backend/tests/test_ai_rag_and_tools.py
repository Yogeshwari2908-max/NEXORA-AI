from tests.conftest import register_and_get_headers


def test_rag_citations_study_tools_graph_and_analytics(test_db_and_client):
    client, _ = test_db_and_client
    headers = register_and_get_headers(client, "Researcher", "research@example.com")

    # 1. Chat before uploading any docs explicitly states library has no indexed docs
    empty_chat = client.post(
        "/api/ai/chat",
        headers=headers,
        json={"query": "What is backpropagation?"},
    )
    assert empty_chat.status_code == 200
    assert empty_chat.json()["grounded"] is False
    assert empty_chat.json()["message"]["citations"] == []

    # 2. Upload two complementary markdown notes
    doc1_content = (
        b"# Supervised Learning Notes\n\n"
        b"Supervised Learning trains models on labeled datasets to perform Regression and Classification. "
        b"Linear Regression predicts continuous numerical values, while Logistic Regression classifies discrete categories. "
        b"Gradient Descent minimizes the loss function iteratively during model training."
    )
    doc2_content = (
        b"# Deep Learning & Neural Networks\n\n"
        b"Neural Networks consist of interconnected layers that learn hierarchical representations. "
        b"Convolutional Neural Networks (CNN) excel at image recognition, while Transformers use self-attention. "
        b"Backpropagation computes gradients for Gradient Descent optimization across deep layers."
    )

    up = client.post(
        "/api/documents/upload",
        headers=headers,
        files=[
            ("files", ("supervised_learning.md", doc1_content, "text/markdown")),
            ("files", ("deep_learning.md", doc2_content, "text/markdown")),
        ],
    )
    assert up.status_code == 201
    docs = up.json()
    doc1_id, doc2_id = docs[0]["id"], docs[1]["id"]

    # 3. Grounded RAG query returns accurate citations
    chat = client.post(
        "/api/ai/chat",
        headers=headers,
        json={"query": "How does Gradient Descent relate to Supervised Learning and Neural Networks?"},
    )
    assert chat.status_code == 200
    cdata = chat.json()
    assert cdata["grounded"] is True
    assert len(cdata["message"]["citations"]) >= 1
    cited_ids = {c["document_id"] for c in cdata["message"]["citations"]}
    assert cited_ids & {doc1_id, doc2_id}

    # Unrelated query returns explicit insufficient info (never fabricates citations)
    offtopic = client.post(
        "/api/ai/chat",
        headers=headers,
        json={"conversation_id": cdata["conversation_id"], "query": "What is the recipe for French croissants?"},
    )
    assert offtopic.status_code == 200
    assert offtopic.json()["grounded"] is False
    assert offtopic.json()["message"]["citations"] == []

    # Streaming chat SSE works
    stream_resp = client.post(
        "/api/ai/chat/stream",
        headers=headers,
        json={"conversation_id": cdata["conversation_id"], "query": "What are CNNs and Transformers?"},
    )
    assert stream_resp.status_code == 200
    assert '"type": "done"' in stream_resp.text

    # 4. Knowledge Graph & Related Documents
    graph = client.get("/api/knowledge/graph", headers=headers)
    assert graph.status_code == 200
    gdata = graph.json()
    assert len(gdata["nodes"]) >= 3
    assert len(gdata["edges"]) >= 2

    related = client.get(f"/api/knowledge/related/{doc1_id}", headers=headers)
    assert related.status_code == 200
    assert related.json()[0]["document_id"] == doc2_id

    # 5. Summarizer, Structured Notes, Flashcards, Quiz, Comparison
    summ = client.post("/api/ai/summarize", headers=headers, json={"document_id": doc1_id, "mode": "short"})
    assert summ.status_code == 200
    assert len(summ.json()["summary"]) > 20

    notes = client.post("/api/ai/generate-notes", headers=headers, json={"document_id": doc1_id})
    assert notes.status_code == 200
    assert len(notes.json()["sections"]) >= 1

    fcs = client.post("/api/ai/generate-flashcards", headers=headers, json={"document_id": doc1_id, "count": 3})
    assert fcs.status_code == 201
    fc_list = fcs.json()
    assert len(fc_list) >= 1
    fc_edit = client.put(
        f"/api/ai/flashcards/{fc_list[0]['id']}",
        headers=headers,
        json={"mastery_score": 0.9, "increment_review": True},
    )
    assert fc_edit.status_code == 200
    assert fc_edit.json()["review_count"] == 1

    quiz = client.post("/api/ai/generate-quiz", headers=headers, json={"document_id": doc2_id, "num_questions": 3})
    assert quiz.status_code == 201
    qdata = quiz.json()
    answers = {q["id"]: q["correct_answer"] for q in qdata["questions"]}
    sub = client.post(f"/api/ai/quizzes/{qdata['id']}/submit", headers=headers, json={"answers": answers})
    assert sub.status_code == 200
    assert sub.json()["score"] == 100.0

    comp = client.post("/api/ai/compare", headers=headers, json={"document_a_id": doc1_id, "document_b_id": doc2_id})
    assert comp.status_code == 200
    assert comp.json()["semantic_similarity"] >= 0.0

    # 6. Bookmarks & Analytics reflect real DB state
    bm = client.post("/api/bookmarks", headers=headers, json={"document_id": doc1_id, "note": "Key ML reference"})
    assert bm.status_code == 201

    analytics = client.get("/api/analytics/overview", headers=headers)
    assert analytics.status_code == 200
    adata = analytics.json()
    assert adata["total_documents"] == 2
    assert adata["indexed_documents"] == 2
    assert adata["total_bookmarks"] == 1
    assert adata["total_quizzes"] == 1
    assert adata["total_flashcards"] == len(fc_list)
    assert adata["total_ai_messages"] >= 4
