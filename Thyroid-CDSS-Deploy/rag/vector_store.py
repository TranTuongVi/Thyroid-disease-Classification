"""Wrapper cho ChromaDB PersistentClient phục vụ lưu trữ và truy vấn vector cục bộ."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional, Sequence

import chromadb


class VectorStore:
    """Quản lý collection ChromaDB cục bộ với không gian độ đo cosine."""

    def __init__(
        self,
        persist_dir: Path | str,
        collection_name: str = "thyroid_rag",
    ) -> None:
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.collection_name = collection_name

        self._client = chromadb.PersistentClient(path=str(self.persist_dir))
        self._collection = self._client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def upsert_chunks(
        self,
        ids: Sequence[str],
        documents: Sequence[str],
        embeddings: Sequence[Sequence[float]],
        metadatas: Sequence[dict[str, Any]],
    ) -> int:
        """Thêm mới hoặc cập nhật các chunks vào ChromaDB."""
        if not ids:
            return 0
        self._collection.upsert(
            ids=list(ids),
            documents=list(documents),
            embeddings=[list(vec) for vec in embeddings],
            metadatas=list(metadatas),
        )
        return len(ids)

    def query(
        self,
        query_embedding: Sequence[float],
        top_k: int = 5,
        where: Optional[dict[str, Any]] = None,
    ) -> list[dict[str, Any]]:
        """Truy vấn top-k chunks gần nhất theo cosine similarity."""
        total = self.count()
        if total == 0:
            return []

        n_results = min(top_k, total)
        kwargs: dict[str, Any] = {
            "query_embeddings": [list(query_embedding)],
            "n_results": n_results,
            "include": ["documents", "metadatas", "distances"],
        }
        if where:
            kwargs["where"] = where

        raw = self._collection.query(**kwargs)
        ids = raw.get("ids", [[]])[0]
        docs = raw.get("documents", [[]])[0]
        metas = raw.get("metadatas", [[]])[0]
        dists = raw.get("distances", [[]])[0]

        results: list[dict[str, Any]] = []
        for cid, doc, meta, dist in zip(ids, docs, metas, dists):
            score = max(0.0, min(1.0, 1.0 - float(dist)))
            results.append(
                {
                    "chunk_id": cid,
                    "content": doc,
                    "metadata": meta or {},
                    "distance": float(dist),
                    "score": score,
                }
            )
        return results

    def delete(
        self,
        ids: Optional[Sequence[str]] = None,
        where: Optional[dict[str, Any]] = None,
    ) -> None:
        """Xóa bản ghi theo danh sách `ids` hoặc bộ lọc `where`."""
        kwargs: dict[str, Any] = {}
        if ids is not None:
            kwargs["ids"] = list(ids)
        if where is not None:
            kwargs["where"] = where
        if kwargs:
            self._collection.delete(**kwargs)

    def count(self) -> int:
        """Trả về tổng số chunks hiện có trong collection."""
        return int(self._collection.count())

    def get_all_chunks(self) -> list[dict[str, Any]]:
        """Lấy toàn bộ chunks hiện có trong collection để xây dựng BM25Index."""
        if self.count() == 0:
            return []
        raw = self._collection.get(include=["documents", "metadatas"])
        ids = raw.get("ids", [])
        docs = raw.get("documents", [])
        metas = raw.get("metadatas", [])
        return [
            {
                "chunk_id": cid,
                "content": doc,
                "metadata": meta or {},
            }
            for cid, doc, meta in zip(ids, docs, metas)
        ]

    def reset(self) -> None:
        """Xóa và tạo lại collection rỗng."""
        self._client.delete_collection(name=self.collection_name)
        self._collection = self._client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )
