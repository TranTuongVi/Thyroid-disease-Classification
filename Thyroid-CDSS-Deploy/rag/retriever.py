"""Bộ truy xuất bằng chứng (Retriever) hỗ trợ Hybrid Search (BM25 + Semantic RRF) và Query Routing."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal, Optional, Sequence

from rag.bm25_index import BM25Index
from rag.embedding_manager import EmbeddingManager
from rag.query_router import QueryRouter
from rag.text_chunker import from_chroma_metadata
from rag.vector_store import VectorStore

SearchMode = Literal["hybrid", "semantic", "bm25"]
_RRF_K = 60


@dataclass(frozen=True)
class EvidenceChunk:
    """Đơn vị bằng chứng truy xuất được từ kho tri thức RAG."""

    chunk_id: str
    content: str
    score: float
    metadata: dict[str, Any]
    citations: list[str]


class Retriever:
    """Truy xuất top-k bằng chứng theo chế độ `hybrid`, `semantic`, hoặc `bm25`."""

    def __init__(
        self,
        vector_store: VectorStore,
        embedding_manager: EmbeddingManager,
        default_top_k: int = 5,
        bm25_index: Optional[BM25Index] = None,
        query_router: Optional[QueryRouter] = None,
    ) -> None:
        self.vector_store = vector_store
        self.embedding_manager = embedding_manager
        self.default_top_k = default_top_k
        self.bm25_index = bm25_index if bm25_index is not None else BM25Index()
        self.query_router = query_router if query_router is not None else QueryRouter()

    @staticmethod
    def _matches_list_filters(
        meta: dict[str, Any],
        rule_ids: Optional[Sequence[int]],
        predicted_class: Optional[str],
    ) -> bool:
        if rule_ids:
            chunk_rules = set(meta.get("related_rule_ids", []))
            if not any(int(rid) in chunk_rules for rid in rule_ids):
                return False
        if predicted_class:
            chunk_classes = {str(c).lower() for c in meta.get("related_classes", [])}
            if predicted_class.lower() not in chunk_classes:
                return False
        return True

    def _ensure_bm25_ready(self) -> None:
        if self.bm25_index.size == 0 and self.vector_store.count() > 0:
            if hasattr(self.vector_store, "get_all_chunks"):
                self.bm25_index.build(self.vector_store.get_all_chunks())

    def _semantic_search(
        self,
        query: str,
        top_k: int,
        rule_ids: Optional[Sequence[int]],
        predicted_class: Optional[str],
        category: Optional[str],
        include_references: bool,
    ) -> list[EvidenceChunk]:
        query_vec = self.embedding_manager.encode_query(query)
        where = {"category": category} if category else None

        needs_post_filter = bool(rule_ids or predicted_class or not include_references)
        if needs_post_filter:
            fetch_k = min(max(self.vector_store.count(), 1), max(top_k * 15, 100))
        else:
            fetch_k = top_k

        raw_hits = self.vector_store.query(
            query_embedding=query_vec,
            top_k=fetch_k,
            where=where,
        )

        evidences: list[EvidenceChunk] = []
        for hit in raw_hits:
            restored_meta = from_chroma_metadata(hit["metadata"])
            if not include_references and restored_meta.get("is_reference_section", False):
                continue
            if (rule_ids or predicted_class) and not self._matches_list_filters(
                restored_meta, rule_ids=rule_ids, predicted_class=predicted_class
            ):
                continue

            evidences.append(
                EvidenceChunk(
                    chunk_id=hit["chunk_id"],
                    content=hit["content"],
                    score=round(float(hit["score"]), 6),
                    metadata=restored_meta,
                    citations=list(restored_meta.get("citations", [])),
                )
            )
            if len(evidences) >= top_k:
                break

        return evidences

    def _bm25_search(
        self,
        query: str,
        top_k: int,
        rule_ids: Optional[Sequence[int]],
        predicted_class: Optional[str],
        category: Optional[str],
        include_references: bool,
    ) -> list[EvidenceChunk]:
        self._ensure_bm25_ready()
        raw_hits = self.bm25_index.search(
            query=query,
            top_k=top_k,
            rule_ids=rule_ids,
            predicted_class=predicted_class,
            category=category,
            include_references=include_references,
        )
        return [
            EvidenceChunk(
                chunk_id=hit["chunk_id"],
                content=hit["content"],
                score=round(float(hit["score"]), 6),
                metadata=hit["metadata"],
                citations=list(hit["metadata"].get("citations", [])),
            )
            for hit in raw_hits
        ]

    @staticmethod
    def _fuse_rrf(
        semantic_hits: list[EvidenceChunk],
        bm25_hits: list[EvidenceChunk],
        top_k: int,
        k_rrf: int = _RRF_K,
    ) -> list[EvidenceChunk]:
        rrf_scores: dict[str, float] = {}
        chunk_map: dict[str, EvidenceChunk] = {}

        for rank, chunk in enumerate(semantic_hits, start=1):
            chunk_map[chunk.chunk_id] = chunk
            rrf_scores[chunk.chunk_id] = rrf_scores.get(chunk.chunk_id, 0.0) + 1.0 / (k_rrf + rank)

        for rank, chunk in enumerate(bm25_hits, start=1):
            chunk_map.setdefault(chunk.chunk_id, chunk)
            rrf_scores[chunk.chunk_id] = rrf_scores.get(chunk.chunk_id, 0.0) + 1.0 / (k_rrf + rank)

        max_possible_rrf = 2.0 / (k_rrf + 1.0)
        ranked_ids = sorted(rrf_scores.keys(), key=lambda cid: rrf_scores[cid], reverse=True)[:top_k]

        fused: list[EvidenceChunk] = []
        for cid in ranked_ids:
            base = chunk_map[cid]
            norm_score = min(1.0, rrf_scores[cid] / max_possible_rrf)
            fused.append(
                EvidenceChunk(
                    chunk_id=base.chunk_id,
                    content=base.content,
                    score=round(norm_score, 6),
                    metadata=base.metadata,
                    citations=base.citations,
                )
            )
        return fused

    def retrieve(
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
        """Truy xuất top-k `EvidenceChunk` phù hợp với truy vấn và bộ lọc."""
        k = top_k if top_k is not None else self.default_top_k
        if k <= 0:
            raise ValueError(f"top_k phải > 0, nhận được {k}.")
        if search_mode not in ("hybrid", "semantic", "bm25"):
            raise ValueError(
                f"search_mode không hợp lệ: {search_mode!r}. Chỉ chấp nhận 'hybrid', 'semantic', hoặc 'bm25'."
            )

        if auto_route:
            routed = self.query_router.route(
                query=query,
                rule_ids=rule_ids,
                predicted_class=predicted_class,
                category=category,
                include_references=include_references,
            )
            eff_rule_ids = routed.rule_ids
            eff_class = routed.predicted_class
            eff_category = routed.category
            eff_inc_ref = routed.include_references
        else:
            eff_rule_ids = list(rule_ids) if rule_ids is not None else None
            eff_class = predicted_class
            eff_category = category
            eff_inc_ref = include_references

        if search_mode == "semantic":
            return self._semantic_search(
                query=query,
                top_k=k,
                rule_ids=eff_rule_ids,
                predicted_class=eff_class,
                category=eff_category,
                include_references=eff_inc_ref,
            )

        if search_mode == "bm25":
            return self._bm25_search(
                query=query,
                top_k=k,
                rule_ids=eff_rule_ids,
                predicted_class=eff_class,
                category=eff_category,
                include_references=eff_inc_ref,
            )

        pool_k = max(k * 4, 20)
        sem_hits = self._semantic_search(
            query=query,
            top_k=pool_k,
            rule_ids=eff_rule_ids,
            predicted_class=eff_class,
            category=eff_category,
            include_references=eff_inc_ref,
        )
        bm25_hits = self._bm25_search(
            query=query,
            top_k=pool_k,
            rule_ids=eff_rule_ids,
            predicted_class=eff_class,
            category=eff_category,
            include_references=eff_inc_ref,
        )
        return self._fuse_rrf(sem_hits, bm25_hits, top_k=k)
