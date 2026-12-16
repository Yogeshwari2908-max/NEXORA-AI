from dataclasses import dataclass
import re
from typing import Optional

from app.document_processing.extractor import ExtractedPage


@dataclass
class TextChunk:
    chunk_index: int
    page_number: Optional[int]
    text: str
    token_count: int


def chunk_pages(
    pages: list[ExtractedPage],
    chunk_size: int = 700,
    chunk_overlap: int = 120,
) -> list[TextChunk]:
    """Split extracted pages into overlapping character-bounded chunks preserving sentence boundaries."""
    if chunk_size < 100:
        chunk_size = 100
    if chunk_overlap >= chunk_size:
        chunk_overlap = max(chunk_size // 4, 20)

    chunks: list[TextChunk] = []
    chunk_idx = 0

    for page in pages:
        text = page.text.strip()
        if not text:
            continue

        # Split into sentences/paragraphs to build clean chunks
        sentences = re.split(r"(?<=[.!?])\s+|\n{2,}", text)
        current_parts: list[str] = []
        current_len = 0

        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue

            # If a single sentence exceeds chunk_size, slice it with overlap
            if len(sentence) > chunk_size:
                if current_parts:
                    joined = " ".join(current_parts).strip()
                    chunks.append(
                        TextChunk(
                            chunk_index=chunk_idx,
                            page_number=page.page_number,
                            text=joined,
                            token_count=len(joined.split()),
                        )
                    )
                    chunk_idx += 1
                    current_parts = []
                    current_len = 0

                step = max(chunk_size - chunk_overlap, 50)
                for start in range(0, len(sentence), step):
                    piece = sentence[start : start + chunk_size].strip()
                    if piece:
                        chunks.append(
                            TextChunk(
                                chunk_index=chunk_idx,
                                page_number=page.page_number,
                                text=piece,
                                token_count=len(piece.split()),
                            )
                        )
                        chunk_idx += 1
                continue

            if current_len + len(sentence) + 1 > chunk_size and current_parts:
                joined = " ".join(current_parts).strip()
                chunks.append(
                    TextChunk(
                        chunk_index=chunk_idx,
                        page_number=page.page_number,
                        text=joined,
                        token_count=len(joined.split()),
                    )
                )
                chunk_idx += 1

                # Keep trailing overlap
                overlap_parts: list[str] = []
                overlap_len = 0
                for prev in reversed(current_parts):
                    if overlap_len + len(prev) + 1 <= chunk_overlap:
                        overlap_parts.insert(0, prev)
                        overlap_len += len(prev) + 1
                    else:
                        break
                current_parts = overlap_parts
                current_len = overlap_len

            current_parts.append(sentence)
            current_len += len(sentence) + 1

        if current_parts:
            joined = " ".join(current_parts).strip()
            if joined:
                chunks.append(
                    TextChunk(
                        chunk_index=chunk_idx,
                        page_number=page.page_number,
                        text=joined,
                        token_count=len(joined.split()),
                    )
                )
                chunk_idx += 1

    return chunks
