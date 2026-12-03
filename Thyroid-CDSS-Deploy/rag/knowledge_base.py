"""Orchestrator `KnowledgeBase` điều phối nạp tài liệu và truy xuất bằng chứng RAG.

Tích hợp chốt an toàn Human-in-the-Loop (STOP-2): từ chối nạp thư mục `fact_sheets/`
nếu chưa có cờ phê duyệt tường minh `allow_unapproved_fact_sheets=True`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Sequence

from rag.bm25_index import BM25Index
from rag.config import RAGConfig
from rag.document_processor import DocumentProcessor
from rag.embedding_manager import EmbeddingManager
from rag.query_router import QueryRouter
from rag.retriever import EvidenceChunk, Retriever, SearchMode
from rag.text_chunker import TextChunker
from rag.vector_store import VectorStore


class KnowledgeBase:
    """Giao diện cấp cao cho kho tri thức cục bộ của module RAG."""

    def __init__(
        self,
        config: Optional[RAGConfig] = None,
        processor: Optional[DocumentProcessor] = None,
        chunker: Optional[TextChunker] = None,
        embedding_manager: Optional[EmbeddingManager] = None,
        vector_store: Optional[VectorStore] = None,
    ) -> None:
        self.config = config or RAGConfig()
        self.processor = processor or DocumentProcessor()
        self.chunker = chunker or TextChunker(
            chunk_size=self.config.chunk_size,
            chunk_overlap=self.config.chunk_overlap,
        )
        self.embedding_manager = embedding_manager or EmbeddingManager(
            model_name=self.config.embedding_model,
            expected_dimension=self.config.embedding_dimension,
            local_files_only=self.config.local_files_only,
        )
        self.vector_store = vector_store or VectorStore(
            persist_dir=self.config.chroma_persist_dir,
            collection_name=self.config.collection_name,
        )
        self.bm25_index = BM25Index()
        self.query_router = QueryRouter()
        self.retriever = Retriever(
            vector_store=self.vector_store,
            embedding_manager=self.embedding_manager,
            default_top_k=self.config.default_top_k,
            bm25_index=self.bm25_index,
            query_router=self.query_router,
        )

    def _guard_fact_sheets(self, directory: Path, allow_unapproved_fact_sheets: bool) -> None:
        resolved = directory.resolve()
        fact_sheets_resolved = self.config.fact_sheets_dir.resolve()
        is_fact_sheets = (
            resolved == fact_sheets_resolved
            or fact_sheets_resolved in resolved.parents
            or "fact_sheets" in resolved.parts
        )
        if is_fact_sheets and not allow_unapproved_fact_sheets:
            raise PermissionError(
                "Chặn nạp Fact Sheets chưa được người nghiên cứu phê duyệt (STOP-2). "
                "Chỉ được phép nạp khi có phê duyệt chính thức và truyền allow_unapproved_fact_sheets=True."
            )

    def ingest_directory(
        self,
        directory: Path | str,
        source_type: str = "project_doc",
        allow_unapproved_fact_sheets: bool = False,
    ) -> int:
        """Đọc, chia chunk, tạo embedding và lưu toàn bộ tài liệu trong thư mục vào ChromaDB."""
        dir_path = Path(directory)
        self._guard_fact_sheets(dir_path, allow_unapproved_fact_sheets=allow_unapproved_fact_sheets)

        docs = self.processor.process_directory(dir_path, source_type=source_type)
        if not docs:
            return 0

        chunks = self.chunker.chunk_documents(docs)
        if not chunks:
            return 0

        embeddings = self.embedding_manager.encode_documents([c.content for c in chunks])
        upserted = self.vector_store.upsert_chunks(
            ids=[c.chunk_id for c in chunks],
            documents=[c.content for c in chunks],
            embeddings=embeddings,
            metadatas=[c.metadata for c in chunks],
        )
        self.bm25_index.build(self.vector_store.get_all_chunks())
        return upserted

    def ingest_project_docs(self, prepare_if_missing: bool = True) -> int:
        """Chuẩn bị (nếu cần) và nạp 6 tài liệu dự án đã duyệt vào kho tri thức."""
        target_dir = self.config.project_docs_dir
        if prepare_if_missing:
            existing = list(target_dir.glob("*")) if target_dir.exists() else []
            if len(existing) < 6:
                self.processor.prepare_project_docs(
                    repo_root=self.config.project_root,
                    target_dir=target_dir,
                )
        return self.ingest_directory(target_dir, source_type="project_doc")

    def retrieve_evidence(
        self,
        query: str,
        rule_ids: Optional[Sequence[int]] = None,
        predicted_class: Optional[str] = None,
        category: Optional[str] = None,
        top_k: Optional[int] = None,
        include_references: bool = False,
        search_mode: SearchMode = "hybrid",
        auto_route: bool = True,
    ) -> list[EvidenceChunk]:
        """Truy xuất bằng chứng phục vụ giải thích kết quả Rule Engine và ML."""
        return self.retriever.retrieve(
            query=query,
            rule_ids=rule_ids,
            predicted_class=predicted_class,
            category=category,
            top_k=top_k,
            include_references=include_references,
            search_mode=search_mode,
            auto_route=auto_route,
        )

    def ensure_ready(self) -> int:
        """Đảm bảo kho tri thức ChromaDB có dữ liệu; tự nạp lại nếu collection đang rỗng."""
        if self.vector_store.count() == 0:
            if self.config.project_docs_dir.exists():
                self.ingest_project_docs(prepare_if_missing=False)
            if self.config.fact_sheets_dir.exists():
                self.ingest_directory(
                    self.config.fact_sheets_dir,
                    source_type="fact_sheet",
                    allow_unapproved_fact_sheets=True,
                )
        return self.vector_store.count()

    def count(self) -> int:
        """Trả về số lượng chunks đang lưu trong kho tri thức."""
        return self.vector_store.count()

    def reset(self) -> None:
        """Xóa toàn bộ dữ liệu trong collection hiện tại và chỉ mục BM25."""
        self.vector_store.reset()
        self.bm25_index.clear()
