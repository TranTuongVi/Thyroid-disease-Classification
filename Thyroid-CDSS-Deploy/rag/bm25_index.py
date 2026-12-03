"""Chỉ mục từ khóa Okapi BM25 thuần Python cho kho tri thức RAG.

Không sử dụng thư viện ngoài. Hỗ trợ tokenizer bảo toàn số thập phân (`6.0`, `65.0`),
DOI (`10.1089/thy.2014.0028`), định danh gạch dưới (`SUSPECT_SECONDARY_HYPOTHYROID`),
và các thuật ngữ sinh hóa/thuật toán (`TSH`, `TT4`, `T4U`, `FTI`, `C5.0`).
"""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any, Optional, Sequence

from rag.text_chunker import from_chroma_metadata

_TOKEN_PATTERN = re.compile(
    r"10\.\d{4,9}/[-._;()/:a-z0-9]+|[a-z0-9_]+(?:[.-][a-z0-9_]+)*",
    re.IGNORECASE,
)


def tokenize_medical_text(text: str) -> list[str]:
    """Tách từ giữ nguyên số thập phân, DOI, ký hiệu gạch dưới và thuật ngữ y khoa."""
    if not text:
        return []
    return [tok.lower().rstrip(".,;)") for tok in _TOKEN_PATTERN.findall(text) if tok.strip(".,;)")]


class BM25Index:
    """Chỉ mục Okapi BM25 hỗ trợ lọc metadata tương thích `Retriever`."""

    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self._docs: list[dict[str, Any]] = []
        self._doc_tfs: list[Counter[str]] = []
        self._doc_lens: list[int] = []
        self._idf: dict[str, float] = {}
        self._avgdl: float = 0.0

    @property
    def size(self) -> int:
        """Số lượng chunks hiện có trong chỉ mục BM25."""
        return len(self._docs)

    def clear(self) -> None:
        """Xóa toàn bộ chỉ mục BM25."""
        self._docs = []
        self._doc_tfs = []
        self._doc_lens = []
        self._idf = {}
        self._avgdl = 0.0

    def build(self, chunks: Sequence[dict[str, Any]]) -> None:
        """Xây dựng chỉ mục BM25 từ danh sách `(chunk_id, content, metadata)`."""
        self.clear()
        if not chunks:
            return

        df: Counter[str] = Counter()
        total_len = 0

        for item in chunks:
            raw_meta = item.get("metadata") or {}
            restored_meta = from_chroma_metadata(raw_meta)
            content = str(item.get("content", ""))
            tokens = tokenize_medical_text(content)
            tf = Counter(tokens)

            self._docs.append(
                {
                    "chunk_id": str(item["chunk_id"]),
                    "content": content,
                    "metadata": restored_meta,
                }
            )
            self._doc_tfs.append(tf)
            doc_len = len(tokens)
            self._doc_lens.append(doc_len)
            total_len += doc_len

            for term in tf.keys():
                df[term] += 1

        n_docs = len(self._docs)
        self._avgdl = total_len / n_docs if n_docs > 0 else 0.0
        self._idf = {
            term: math.log((n_docs - freq + 0.5) / (freq + 0.5) + 1.0)
            for term, freq in df.items()
        }

    @staticmethod
    def _matches_filters(
        meta: dict[str, Any],
        rule_ids: Optional[Sequence[int]],
        predicted_class: Optional[str],
        category: Optional[str],
        include_references: bool,
    ) -> bool:
        if not include_references and meta.get("is_reference_section", False):
            return False
        if category and meta.get("category") != category:
            return False
        if rule_ids:
            chunk_rules = set(meta.get("related_rule_ids", []))
            if not any(int(rid) in chunk_rules for rid in rule_ids):
                return False
        if predicted_class:
            chunk_classes = {str(c).lower() for c in meta.get("related_classes", [])}
            if predicted_class.lower() not in chunk_classes:
                return False
        return True

    def search(
        self,
        query: str,
        top_k: int = 5,
        rule_ids: Optional[Sequence[int]] = None,
        predicted_class: Optional[str] = None,
        category: Optional[str] = None,
        include_references: bool = False,
    ) -> list[dict[str, Any]]:
        """Truy vấn top-k chunks bằng Okapi BM25 kèm lọc metadata."""
        if not self._docs or top_k <= 0:
            return []

        query_tokens = tokenize_medical_text(query)
        if not query_tokens:
            return []

        scored: list[tuple[float, int]] = []
        avgdl = self._avgdl if self._avgdl > 0 else 1.0

        for idx, doc in enumerate(self._docs):
            if not self._matches_filters(
                doc["metadata"],
                rule_ids=rule_ids,
                predicted_class=predicted_class,
                category=category,
                include_references=include_references,
            ):
                continue

            tf = self._doc_tfs[idx]
            doc_len = self._doc_lens[idx]
            score = 0.0
            for term in query_tokens:
                if term not in tf:
                    continue
                idf = self._idf.get(term, 0.0)
                freq = tf[term]
                denom = freq + self.k1 * (1.0 - self.b + self.b * (doc_len / avgdl))
                score += idf * ((freq * (self.k1 + 1.0)) / denom)

            if score > 0.0:
                scored.append((score, idx))

        scored.sort(key=lambda x: x[0], reverse=True)
        top_hits = scored[:top_k]
        if not top_hits:
            return []

        max_score = top_hits[0][0]
        results: list[dict[str, Any]] = []
        for raw_score, idx in top_hits:
            doc = self._docs[idx]
            norm_score = min(1.0, raw_score / max_score) if max_score > 0 else 0.0
            results.append(
                {
                    "chunk_id": doc["chunk_id"],
                    "content": doc["content"],
                    "metadata": doc["metadata"],
                    "bm25_score": raw_score,
                    "score": round(norm_score, 6),
                }
            )
        return results
