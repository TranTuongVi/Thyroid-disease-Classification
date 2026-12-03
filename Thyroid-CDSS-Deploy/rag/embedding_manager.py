"""Quản lý mô hình embedding cục bộ cho module RAG (`all-MiniLM-L6-v2`).

Hỗ trợ lazy loading để tránh tốn RAM/thời gian khi khởi tạo nếu chưa cần suy luận,
đảm bảo vector đầu ra luôn có số chiều 384 và chạy 100% cục bộ.
"""

from __future__ import annotations

from typing import Optional, Sequence

from sentence_transformers import SentenceTransformer


class EmbeddingManager:
    """Wrapper cho `SentenceTransformer` phục vụ mã hóa tài liệu và câu truy vấn."""

    def __init__(
        self,
        model_name: str = "all-MiniLM-L6-v2",
        expected_dimension: int = 384,
        device: Optional[str] = None,
        local_files_only: bool = True,
    ) -> None:
        self.model_name = model_name
        self.expected_dimension = expected_dimension
        self.device = device
        self.local_files_only = local_files_only
        self._model: Optional[SentenceTransformer] = None

    @property
    def is_loaded(self) -> bool:
        """Kiểm tra mô hình đã được nạp vào bộ nhớ hay chưa."""
        return self._model is not None

    def _get_model_dimension(self) -> Optional[int]:
        if self._model is None:
            return None
        if hasattr(self._model, "get_embedding_dimension"):
            dim = self._model.get_embedding_dimension()
        else:
            dim = self._model.get_sentence_embedding_dimension()
        return int(dim) if dim is not None else None

    @property
    def dimension(self) -> int:
        """Trả về số chiều vector embedding (mặc định 384 cho `all-MiniLM-L6-v2`)."""
        dim = self._get_model_dimension()
        return dim if dim is not None else self.expected_dimension

    def load_model(self) -> SentenceTransformer:
        """Nạp mô hình embedding (ưu tiên cache cục bộ, tự tải từ HuggingFace Hub nếu chưa có)."""
        if self._model is None:
            try:
                self._model = SentenceTransformer(
                    self.model_name,
                    device=self.device,
                    local_files_only=self.local_files_only,
                )
            except Exception:
                if not self.local_files_only:
                    raise
                self._model = SentenceTransformer(
                    self.model_name,
                    device=self.device,
                    local_files_only=False,
                )
            actual_dim = self._get_model_dimension()
            if actual_dim is not None and actual_dim != self.expected_dimension:
                raise ValueError(
                    f"Số chiều embedding không khớp: kỳ vọng {self.expected_dimension}, "
                    f"thực tế {actual_dim}."
                )
        return self._model

    def encode_documents(
        self,
        texts: Sequence[str],
        batch_size: int = 32,
        normalize: bool = True,
    ) -> list[list[float]]:
        """Mã hóa danh sách đoạn văn bản sang danh sách vector 384 chiều."""
        if not texts:
            return []
        model = self.load_model()
        embeddings = model.encode(
            list(texts),
            batch_size=batch_size,
            normalize_embeddings=normalize,
            show_progress_bar=False,
        )
        return [vec.tolist() for vec in embeddings]

    def encode_query(self, query: str, normalize: bool = True) -> list[float]:
        """Mã hóa một câu truy vấn sang vector 384 chiều."""
        if not query or not query.strip():
            raise ValueError("Câu truy vấn không được để trống.")
        model = self.load_model()
        embedding = model.encode(
            query.strip(),
            normalize_embeddings=normalize,
            show_progress_bar=False,
        )
        return embedding.tolist()
