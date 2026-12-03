"""Bộ chia nhỏ văn bản (Text Chunker) bảo toàn ngữ cảnh section và tương thích ChromaDB.

Sử dụng `MarkdownHeaderTextSplitter` (cho tài liệu Markdown) kết hợp với
`RecursiveCharacterTextSplitter` (`chunk_size=800`, `chunk_overlap=120` theo ký tự).
Giới hạn này phù hợp với `all-MiniLM-L6-v2` (tối đa 256 wordpieces ~ 1000 ký tự).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

from rag.document_processor import DocumentProcessor, ProcessedDocument

_SINGLE_CLASS_FACT_SHEETS: dict[str, str] = {
    "primary_hypothyroidism.md": "primary",
    "compensated_hypothyroidism.md": "compensated",
    "secondary_hypothyroidism.md": "secondary",
}

_LIST_METADATA_KEYS = (
    "related_classes",
    "related_attributes",
    "related_rule_ids",
    "citations",
)


@dataclass(frozen=True)
class TextChunk:
    """Một đoạn văn bản sau khi chia nhỏ, sẵn sàng để tạo embedding và lưu ChromaDB."""

    chunk_id: str
    content: str
    metadata: dict[str, Any]
    chunk_index: int


def to_chroma_metadata(metadata: dict[str, Any]) -> dict[str, str | int | float | bool]:
    """Chuyển metadata sang kiểu nguyên thủy hợp lệ của ChromaDB (`str|int|float|bool`)."""
    chroma_meta: dict[str, str | int | float | bool] = {}
    for key, value in metadata.items():
        if isinstance(value, (str, int, float, bool)):
            chroma_meta[key] = value
        elif isinstance(value, (list, tuple)):
            chroma_meta[key] = json.dumps(list(value), ensure_ascii=False)
        elif value is None:
            chroma_meta[key] = ""
        else:
            chroma_meta[key] = str(value)
    return chroma_meta


def from_chroma_metadata(metadata: dict[str, Any]) -> dict[str, Any]:
    """Khôi phục các trường danh sách từ metadata lưu trong ChromaDB."""
    restored = dict(metadata)
    for key in _LIST_METADATA_KEYS:
        raw_val = restored.get(key)
        if isinstance(raw_val, str):
            try:
                parsed = json.loads(raw_val)
                if isinstance(parsed, list):
                    restored[key] = parsed
                    continue
            except json.JSONDecodeError:
                pass
            restored[key] = [item.strip() for item in raw_val.split(",") if item.strip()]
    return restored


class TextChunker:
    """Chia `ProcessedDocument` thành các `TextChunk` giữ nguyên thông tin section."""

    def __init__(self, chunk_size: int = 800, chunk_overlap: int = 120) -> None:
        if chunk_size <= 0:
            raise ValueError(f"chunk_size phải > 0, nhận được {chunk_size}.")
        if chunk_overlap < 0 or chunk_overlap >= chunk_size:
            raise ValueError(
                f"chunk_overlap phải nằm trong [0, chunk_size), nhận được {chunk_overlap}."
            )

        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

        self._md_splitter = MarkdownHeaderTextSplitter(
            headers_to_split_on=[
                ("#", "h1"),
                ("##", "h2"),
                ("###", "h3"),
            ],
            strip_headers=False,
        )
        self._char_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=["\n\n", "\n", ". ", " ", ""],
        )

    @staticmethod
    def _build_section_label(header_meta: dict[str, Any], default_section: str) -> str:
        parts = [
            str(header_meta[key]).strip()
            for key in ("h1", "h2", "h3")
            if key in header_meta and str(header_meta[key]).strip()
        ]
        return " > ".join(parts) if parts else default_section

    @staticmethod
    def _has_substantive_body(text: str) -> bool:
        body_only = re.sub(r"(?m)^#{1,6}\s+.*$", "", text).strip()
        return len(body_only) >= 20

    def chunk_document(self, doc: ProcessedDocument) -> list[TextChunk]:
        """Chia một `ProcessedDocument` thành danh sách `TextChunk`."""
        base_meta = doc.to_metadata_dict()
        is_markdown = doc.source_document.lower().endswith(".md")

        raw_segments: list[tuple[str, str]] = []
        if is_markdown:
            md_docs = self._md_splitter.split_text(doc.content)
            for md_doc in md_docs:
                sec_label = self._build_section_label(md_doc.metadata, doc.section)
                sub_chunks = self._char_splitter.split_text(md_doc.page_content)
                for text in sub_chunks:
                    stripped = text.strip()
                    if stripped and self._has_substantive_body(stripped):
                        raw_segments.append((sec_label, stripped))
        else:
            for text in self._char_splitter.split_text(doc.content):
                stripped = text.strip()
                if stripped and self._has_substantive_body(stripped):
                    raw_segments.append((doc.section, stripped))

        fallback_class = _SINGLE_CLASS_FACT_SHEETS.get(doc.source_document)
        chunks: list[TextChunk] = []
        for idx, (section_label, text) in enumerate(raw_segments):
            chunk_classes, chunk_attrs, chunk_rule_ids, chunk_citations = (
                DocumentProcessor.extract_metadata_tags(text)
            )
            if not chunk_classes and fallback_class is not None:
                chunk_classes = [fallback_class]

            chunk_meta = dict(base_meta)
            chunk_meta["section"] = section_label
            chunk_meta["chunk_index"] = idx
            chunk_meta["is_reference_section"] = section_label.lower().endswith("references")
            chunk_meta["related_classes"] = chunk_classes
            chunk_meta["related_attributes"] = chunk_attrs
            chunk_meta["related_rule_ids"] = chunk_rule_ids
            chunk_meta["citations"] = chunk_citations

            chunk_id = f"{doc.source_type}__{doc.source_document}__chunk_{idx:04d}"
            chunks.append(
                TextChunk(
                    chunk_id=chunk_id,
                    content=text,
                    metadata=to_chroma_metadata(chunk_meta),
                    chunk_index=idx,
                )
            )

        return chunks

    def chunk_documents(self, docs: list[ProcessedDocument]) -> list[TextChunk]:
        """Chia hàng loạt nhiều `ProcessedDocument`."""
        all_chunks: list[TextChunk] = []
        for doc in docs:
            all_chunks.extend(self.chunk_document(doc))
        return all_chunks
