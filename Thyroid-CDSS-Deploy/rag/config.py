"""Cấu hình tập trung cho module RAG của hệ thống Thyroid-CDSS.

Mọi đường dẫn được tính tương đối từ vị trí file hiện tại (`Path(__file__).resolve().parent`),
tuyệt đối không hardcode đường dẫn tuyệt đối phụ thuộc máy tính.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

RAG_ROOT_DIR: Path = Path(__file__).resolve().parent
PROJECT_ROOT_DIR: Path = RAG_ROOT_DIR.parent


@dataclass(frozen=True)
class RAGConfig:
    """Cấu hình chuẩn cho pipeline RAG cục bộ (ChromaDB + all-MiniLM-L6-v2)."""

    # Lưu ý kỹ thuật: all-MiniLM-L6-v2 có max_seq_length = 256 wordpieces (~1000 ký tự).
    # Đặt chunk_size = 800 và chunk_overlap = 120 theo ký tự để tránh cắt cụt token khi embed.
    chunk_size: int = 800
    chunk_overlap: int = 120

    embedding_model: str = "all-MiniLM-L6-v2"
    embedding_dimension: int = 384
    local_files_only: bool = True

    collection_name: str = "thyroid_rag"
    default_top_k: int = 5

    rag_dir: Path = RAG_ROOT_DIR
    project_root: Path = PROJECT_ROOT_DIR
    chroma_persist_dir: Path = RAG_ROOT_DIR / "chroma_db"
    documents_dir: Path = RAG_ROOT_DIR / "documents"
    project_docs_dir: Path = RAG_ROOT_DIR / "documents" / "project_docs"
    fact_sheets_dir: Path = RAG_ROOT_DIR / "documents" / "fact_sheets"
    verification_reports_dir: Path = RAG_ROOT_DIR / "documents" / "verification_reports"

    def __post_init__(self) -> None:
        if self.chunk_size <= 0:
            raise ValueError(f"chunk_size phải > 0, nhận được {self.chunk_size}.")
        if self.chunk_overlap < 0 or self.chunk_overlap >= self.chunk_size:
            raise ValueError(
                f"chunk_overlap phải nằm trong [0, chunk_size), nhận được {self.chunk_overlap}."
            )
        if self.default_top_k <= 0:
            raise ValueError(f"default_top_k phải > 0, nhận được {self.default_top_k}.")
