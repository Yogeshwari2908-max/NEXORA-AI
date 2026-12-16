import csv
import io
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import pymupdf
from docx import Document as DocxDocument
from PIL import Image

logger = logging.getLogger(__name__)

ALLOWED_EXTENSIONS = {"pdf", "docx", "txt", "md", "csv", "png", "jpg", "jpeg"}

_ocr_engine = None


def _get_ocr_engine():
    global _ocr_engine
    if _ocr_engine is None:
        from rapidocr_onnxruntime import RapidOCR

        _ocr_engine = RapidOCR()
    return _ocr_engine


def run_ocr_on_image_bytes(image_bytes: bytes) -> str:
    """Extract text from image bytes using RapidOCR."""
    try:
        ocr = _get_ocr_engine()
        result, _ = ocr(image_bytes)
        if not result:
            return ""
        lines = [item[1].strip() for item in result if len(item) >= 2 and item[1]]
        return "\n".join(lines)
    except Exception as exc:
        logger.warning("OCR extraction failed: %s", exc)
        return ""


@dataclass
class ExtractedPage:
    page_number: int
    text: str


@dataclass
class ExtractionResult:
    pages: list[ExtractedPage]
    full_text: str
    page_count: int
    word_count: int
    metadata: dict[str, Any] = field(default_factory=dict)


def validate_file_type_and_content(filename: str, data: bytes) -> str:
    """Validate file extension and basic binary signature."""
    ext = Path(filename).suffix.lower().lstrip(".")
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file type '.{ext}'. Allowed types: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
        )
    if not data:
        raise ValueError("Uploaded file is empty.")

    if ext == "pdf" and not data.lstrip().startswith(b"%PDF"):
        raise ValueError("Invalid PDF file signature.")
    if ext == "docx" and not data.startswith(b"PK"):
        raise ValueError("Invalid DOCX archive signature.")
    if ext in {"png", "jpg", "jpeg"}:
        try:
            with Image.open(io.BytesIO(data)) as img:
                img.verify()
        except Exception as exc:
            raise ValueError("Invalid or corrupted image file.") from exc

    return "jpg" if ext == "jpeg" else ext


def clean_extracted_text(text: str) -> str:
    """Normalize whitespace while preserving paragraph structure."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_document(file_type: str, data: bytes, filename: str) -> ExtractionResult:
    """Extract text, page boundaries, and metadata from supported document formats."""
    ext = file_type.lower()
    pages: list[ExtractedPage] = []
    meta: dict[str, Any] = {"ocr_used": False}

    if ext == "pdf":
        with pymupdf.open(stream=data, filetype="pdf") as pdf_doc:
            pdf_meta = pdf_doc.metadata or {}
            if pdf_meta.get("author"):
                meta["author"] = pdf_meta["author"]
            if pdf_meta.get("title"):
                meta["title_hint"] = pdf_meta["title"]

            for idx, page in enumerate(pdf_doc, start=1):
                page_text = clean_extracted_text(page.get_text("text") or "")
                if len(page_text) < 20 and page.get_images(full=True):
                    pix = page.get_pixmap(dpi=180)
                    ocr_text = clean_extracted_text(run_ocr_on_image_bytes(pix.tobytes("png")))
                    if ocr_text:
                        page_text = ocr_text
                        meta["ocr_used"] = True
                if page_text:
                    pages.append(ExtractedPage(page_number=idx, text=page_text))
            page_count = max(len(pdf_doc), 1)

    elif ext == "docx":
        doc = DocxDocument(io.BytesIO(data))
        blocks: list[str] = []
        for p in doc.paragraphs:
            txt = p.text.strip()
            if txt:
                blocks.append(txt)
        for table in doc.tables:
            for row in table.rows:
                row_vals = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if row_vals:
                    blocks.append(" | ".join(row_vals))
        if doc.core_properties.author:
            meta["author"] = doc.core_properties.author
        if doc.core_properties.title:
            meta["title_hint"] = doc.core_properties.title

        joined = clean_extracted_text("\n\n".join(blocks))
        if joined:
            # Split into virtual pages (~450 words each) for citation navigation
            words = joined.split()
            if len(words) <= 450:
                pages.append(ExtractedPage(page_number=1, text=joined))
            else:
                for i in range(0, len(words), 450):
                    pages.append(
                        ExtractedPage(
                            page_number=(i // 450) + 1,
                            text=" ".join(words[i : i + 450]),
                        )
                    )
        page_count = max(len(pages), 1)

    elif ext in {"txt", "md"}:
        try:
            decoded = data.decode("utf-8")
        except UnicodeDecodeError:
            decoded = data.decode("latin-1", errors="replace")
        cleaned = clean_extracted_text(decoded)
        if cleaned:
            pages.append(ExtractedPage(page_number=1, text=cleaned))
        page_count = 1

    elif ext == "csv":
        try:
            decoded = data.decode("utf-8")
        except UnicodeDecodeError:
            decoded = data.decode("latin-1", errors="replace")
        reader = csv.reader(io.StringIO(decoded))
        rows = list(reader)
        if rows:
            headers = rows[0]
            lines = []
            for row_idx, row in enumerate(rows[1:], start=1):
                pairs = [
                    f"{headers[i].strip() if i < len(headers) else f'col_{i}'}: {val.strip()}"
                    for i, val in enumerate(row)
                    if val.strip()
                ]
                if pairs:
                    lines.append(f"Row {row_idx} - " + "; ".join(pairs))
            if not lines:
                lines = [", ".join(headers)]
            cleaned = clean_extracted_text("\n".join(lines))
            if cleaned:
                pages.append(ExtractedPage(page_number=1, text=cleaned))
            meta["row_count"] = max(len(rows) - 1, 0)
            meta["columns"] = headers
        page_count = 1

    elif ext in {"png", "jpg", "jpeg"}:
        meta["ocr_used"] = True
        with Image.open(io.BytesIO(data)) as img:
            meta["dimensions"] = f"{img.width}x{img.height}"
        ocr_text = clean_extracted_text(run_ocr_on_image_bytes(data))
        if ocr_text:
            pages.append(ExtractedPage(page_number=1, text=ocr_text))
        page_count = 1

    else:
        raise ValueError(f"Unsupported format: {ext}")

    full_text = "\n\n".join(p.text for p in pages).strip()
    word_count = len(full_text.split()) if full_text else 0

    return ExtractionResult(
        pages=pages,
        full_text=full_text,
        page_count=page_count,
        word_count=word_count,
        metadata=meta,
    )
