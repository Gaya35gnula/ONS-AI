from __future__ import annotations

import math
import re
from typing import Dict, List
from uuid import UUID

from sqlalchemy.orm import Session

try:
    from backend.embedding_service import EmbeddingService, EMBEDDING_DIMENSION
    from backend.models.employee_knowledge import EmployeeKnowledge, EmployeeKnowledgeChunk
except ImportError:
    from embedding_service import EmbeddingService, EMBEDDING_DIMENSION
    from models.employee_knowledge import EmployeeKnowledge, EmployeeKnowledgeChunk

CHUNK_WORD_LIMIT = 350
CHUNK_WORD_OVERLAP = 60
TOP_K_RESULTS = 5


def _normalize_text(value: str) -> str:
    return " ".join((value or "").split()).strip()


def _split_pages(text: str) -> List[Dict[str, str | int]]:
    raw = text or ""
    marker_pattern = re.compile(r"\[\[PAGE:(\d+)\]\]")
    matches = list(marker_pattern.finditer(raw))

    if not matches:
        cleaned = raw.strip()
        return [{"page_number": 1, "text": cleaned}] if cleaned else []

    pages: List[Dict[str, str | int]] = []
    for index, match in enumerate(matches):
        page_number = int(match.group(1))
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(raw)
        page_text = raw[start:end].strip()
        if page_text:
            pages.append({"page_number": page_number, "text": page_text})
    return pages


def _split_into_paragraphs(text: str) -> List[str]:
    sections = re.split(r"\n\s*\n", text)
    paragraphs: List[str] = []
    for section in sections:
        cleaned = _normalize_text(section)
        if not cleaned:
            continue
        sentence_parts = re.split(r"(?<=[\.!?])\s+(?=[A-Z0-9])", cleaned)
        if len(cleaned.split()) <= CHUNK_WORD_LIMIT:
            paragraphs.append(cleaned)
            continue
        buffer = ""
        for sentence in sentence_parts:
            candidate = (buffer + " " + sentence).strip() if buffer else sentence.strip()
            if len(candidate.split()) <= CHUNK_WORD_LIMIT:
                buffer = candidate
            else:
                if buffer:
                    paragraphs.append(buffer)
                buffer = sentence.strip()
        if buffer:
            paragraphs.append(buffer)
    return paragraphs


def _chunk_paragraph(paragraph: str) -> List[str]:
    words = paragraph.split()
    if not words:
        return []

    chunks: List[str] = []
    start = 0
    while start < len(words):
        end = min(start + CHUNK_WORD_LIMIT, len(words))
        segment = " ".join(words[start:end]).strip()
        if segment:
            chunks.append(segment)
        if end >= len(words):
            break
        start = max(end - CHUNK_WORD_OVERLAP, 0)
    return chunks


def _build_structured_chunks(text: str) -> List[Dict[str, int | str]]:
    pages = _split_pages(text)
    structured: List[Dict[str, int | str]] = []
    for page in pages:
        page_number = int(page["page_number"])
        paragraphs = _split_into_paragraphs(str(page["text"]))
        for paragraph_index, paragraph in enumerate(paragraphs):
            para_chunks = _chunk_paragraph(paragraph)
            for chunk_index, chunk_text in enumerate(para_chunks):
                structured.append(
                    {
                        "text": chunk_text,
                        "page_number": page_number,
                        "paragraph_index": paragraph_index,
                        "chunk_index": chunk_index,
                    }
                )
    return structured


def index_knowledge_entry(
    db: Session,
    embedding_service: EmbeddingService,
    entry: EmployeeKnowledge,
) -> None:
    raw_text = entry.raw_content.strip()
    db.query(EmployeeKnowledgeChunk).filter(EmployeeKnowledgeChunk.knowledge_id == entry.id).delete(synchronize_session=False)
    if not raw_text:
        return

    chunks = _build_structured_chunks(raw_text)
    if not chunks:
        return

    for index, chunk in enumerate(chunks):
        chunk_text = str(chunk.get("text") or "").strip()
        if not chunk_text:
            continue
        embedding = embedding_service.embed_text(chunk_text)
        # Ensure embedding matches expected dimension even on fallback
        if len(embedding) != EMBEDDING_DIMENSION:
            embedding = EmbeddingService._resize_vector(embedding, EMBEDDING_DIMENSION)

        chunk = EmployeeKnowledgeChunk(
            knowledge_id=entry.id,
            employee_id=entry.employee_id,
            org_id=entry.org_id,
            knowledge_type=entry.type,
            title=entry.title,
            chunk_index=index,
            chunk_text=chunk_text,
            embedding=embedding,
            knowledge_source_id=entry.knowledge_source_id,
            metadata_store={
                "source_title": entry.title,
                "knowledge_type": entry.type,
                "chunk_index": index,
                "page_number": int(chunk.get("page_number") or 1),
                "paragraph_index": int(chunk.get("paragraph_index") or 0),
                "intra_paragraph_chunk_index": int(chunk.get("chunk_index") or 0),
                "knowledge_source_id": str(entry.knowledge_source_id) if entry.knowledge_source_id else None,
                "knowledge_id": str(entry.id),
                "org_id": str(entry.org_id),
                "employee_id": str(entry.employee_id),
            },
        )
        db.add(chunk)
    db.flush()


def _cosine_similarity(vector_a: List[float], vector_b: List[float]) -> float:
    if not vector_a or not vector_b:
        return -1.0
    length = min(len(vector_a), len(vector_b))
    if length == 0:
        return -1.0
    dot = sum(vector_a[i] * vector_b[i] for i in range(length))
    norm_a = math.sqrt(sum(vector_a[i] ** 2 for i in range(length)))
    norm_b = math.sqrt(sum(vector_b[i] ** 2 for i in range(length)))
    if norm_a == 0.0 or norm_b == 0.0:
        return -1.0
    return dot / (norm_a * norm_b)


def retrieve_knowledge(
    db: Session,
    embedding_service: EmbeddingService,
    employee_id: UUID,
    org_id: UUID,
    query: str,
    limit: int = TOP_K_RESULTS,
) -> List[Dict[str, str]]:
    normalized_query = query.strip()
    if not normalized_query:
        return []

    query_embedding = embedding_service.embed_text(normalized_query)

    results = (
        db.query(EmployeeKnowledgeChunk)
        .filter(
            EmployeeKnowledgeChunk.employee_id == employee_id,
            EmployeeKnowledgeChunk.org_id == org_id,
        )
        .all()
    )

    scored: List[tuple[float, EmployeeKnowledgeChunk]] = []
    for chunk in results:
        chunk_embedding = chunk.embedding or []
        similarity = _cosine_similarity(query_embedding, chunk_embedding)
        scored.append((similarity, chunk))

    scored.sort(key=lambda item: item[0], reverse=True)
    top_scored = [(score, chunk) for score, chunk in scored[:limit] if score > -1]

    formatted: List[Dict[str, str]] = []
    for score, chunk in top_scored:
        metadata = chunk.metadata_store or {}
        formatted.append(
            {
                "text": chunk.chunk_text,
                "title": metadata.get("source_title", chunk.title),
                "knowledge_type": metadata.get("knowledge_type", chunk.knowledge_type),
                "knowledge_source_id": str(chunk.knowledge_source_id) if chunk.knowledge_source_id else None,
                "knowledge_id": metadata.get("knowledge_id"),
                "page_number": metadata.get("page_number"),
                "paragraph_index": metadata.get("paragraph_index"),
                "chunk_index": metadata.get("intra_paragraph_chunk_index", metadata.get("chunk_index")),
                "score": round(float(score), 5),
            }
        )
    return formatted