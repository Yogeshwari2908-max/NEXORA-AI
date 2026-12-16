import io

import pymupdf
from docx import Document as DocxDocument
from PIL import Image, ImageDraw

from app.ai.embeddings import cosine_similarity, embed_texts
from app.document_processing.chunker import chunk_pages
from app.document_processing.extractor import ExtractedPage, extract_document
from tests.conftest import register_and_get_headers


def _make_pdf_bytes(pages_text: list[str]) -> bytes:
    doc = pymupdf.open()
    for text in pages_text:
        page = doc.new_page()
        page.insert_text((72, 72), text)
    return doc.tobytes()


def _make_docx_bytes(paragraphs: list[str]) -> bytes:
    doc = DocxDocument()
    for p in paragraphs:
        doc.add_paragraph(p)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_extraction_and_chunking_across_formats():
    pdf_bytes = _make_pdf_bytes([
        "Machine Learning Foundations. Supervised learning maps inputs to labeled outputs using regression or classification.",
        "Deep Learning uses neural networks such as CNNs and Transformers for representation learning.",
    ])
    pdf_res = extract_document("pdf", pdf_bytes, "ml.pdf")
    assert pdf_res.page_count == 2
    assert "Supervised learning" in pdf_res.full_text
    assert pdf_res.word_count > 15

    docx_bytes = _make_docx_bytes([
        "Sales Forecasting Overview",
        "Time-series forecasting and demand prediction models estimate future revenue using historical seasonal patterns.",
    ])
    docx_res = extract_document("docx", docx_bytes, "sales.docx")
    assert "Time-series forecasting" in docx_res.full_text

    csv_res = extract_document("csv", b"model,accuracy,task\nRandomForest,0.92,Classification\nXGBoost,0.95,Regression", "metrics.csv")
    assert "RandomForest" in csv_res.full_text
    assert "XGBoost" in csv_res.full_text

    # Overlapping chunker preserves page numbers
    long_text = " ".join([f"Sentence number {i} explains gradient descent optimization." for i in range(40)])
    chunks = chunk_pages([ExtractedPage(page_number=3, text=long_text)], chunk_size=300, chunk_overlap=80)
    assert len(chunks) >= 3
    assert all(c.page_number == 3 for c in chunks)


def test_embedding_similarity_direction():
    vecs = embed_texts([
        "neural networks and backpropagation in deep learning",
        "deep learning architectures use neural networks",
        "cooking pasta with basil and tomato sauce",
    ])
    assert len(vecs) == 3
    sim_related = cosine_similarity(vecs[0], vecs[1])
    sim_unrelated = cosine_similarity(vecs[0], vecs[2])
    assert sim_related > sim_unrelated


def test_upload_validation_dedup_and_hybrid_search(test_db_and_client):
    client, _ = test_db_and_client
    headers = register_and_get_headers(client, "Tester", "tester@example.com")

    # Unsupported extension rejected
    bad_ext = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"files": ("malware.exe", b"MZ123", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    # Fake PDF rejected
    fake_pdf = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"files": ("fake.pdf", b"Not actually a pdf", "application/pdf")},
    )
    assert fake_pdf.status_code == 400

    # Upload real PDF & DOCX
    pdf_bytes = _make_pdf_bytes([
        "Sales Forecasting & Demand Prediction. Businesses use time-series forecasting, ARIMA, and revenue estimation to predict future sales."
    ])
    up = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"files": ("sales_forecasting.pdf", pdf_bytes, "application/pdf")},
    )
    assert up.status_code == 201
    doc_id = up.json()[0]["id"]

    # Duplicate hash rejected
    dup = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"files": ("copy_sales.pdf", pdf_bytes, "application/pdf")},
    )
    assert dup.status_code == 409

    # Verify indexed status & chunks stored
    detail = client.get(f"/api/documents/{doc_id}", headers=headers)
    assert detail.status_code == 200
    data = detail.json()
    assert data["processing_status"] == "indexed"
    assert data["chunk_count"] >= 1
    assert len(data["chunks"]) == data["chunk_count"]

    # Intent-based search ("Methods used to predict future sales") finds sales forecasting doc
    search = client.post(
        "/api/search/hybrid",
        headers=headers,
        json={"query": "Methods used to predict future sales", "mode": "hybrid"},
    )
    assert search.status_code == 200
    sdata = search.json()
    assert sdata["total"] >= 1
    assert sdata["results"][0]["document_id"] == doc_id
    assert "<mark>" in sdata["results"][0]["highlighted_excerpt"]

    # Blank image fails OCR cleanly instead of claiming indexed
    img = Image.new("RGB", (120, 60), color=(255, 255, 255))
    img_buf = io.BytesIO()
    img.save(img_buf, format="PNG")
    blank_up = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"files": ("blank.png", img_buf.getvalue(), "image/png")},
    )
    assert blank_up.status_code == 201
    blank_id = blank_up.json()[0]["id"]
    blank_detail = client.get(f"/api/documents/{blank_id}", headers=headers)
    assert blank_detail.json()["processing_status"] == "failed"
