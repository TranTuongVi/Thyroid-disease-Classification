"""Bộ nén ngữ cảnh (ContextCompressor) giúp giảm token đầu vào cho Cloud LLM."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from llm.schemas import PromptContext


class ContextCompressor:
    """Giới hạn số chunk RAG (mặc định Top-2), nén độ dài đoạn trích và lịch sử chat."""

    def __init__(
        self,
        max_rag_chunks: int = 2,
        max_chunk_chars: int = 500,
        max_history_turns: int = 2,
    ) -> None:
        self.max_rag_chunks = max_rag_chunks
        self.max_chunk_chars = max_chunk_chars
        self.max_history_turns = max_history_turns

    def compress_evidence_items(
        self, evidence_items: Sequence[Mapping[str, Any]]
    ) -> tuple[Mapping[str, Any], ...]:
        """Giữ lại tối đa `max_rag_chunks` đoạn bằng chứng và cắt gọn nội dung dài."""
        compressed: list[dict[str, Any]] = []
        for item in list(evidence_items)[: self.max_rag_chunks]:
            copy_item = dict(item)
            content = str(copy_item.get("content", "")).strip()
            if len(content) > self.max_chunk_chars:
                copy_item["content"] = content[: self.max_chunk_chars].rstrip() + "..."
            compressed.append(copy_item)
        return tuple(compressed)

    def compress_history(
        self, history: Sequence[Mapping[str, str]]
    ) -> list[dict[str, str]]:
        """Chỉ giữ lại `max_history_turns` lượt hội thoại gần nhất."""
        if not history:
            return []
        max_msgs = self.max_history_turns * 2
        return [
            {"role": str(m.get("role", "user")), "content": str(m.get("content", ""))[:400]}
            for m in list(history)[-max_msgs:]
        ]

    def compress_context(self, context: PromptContext) -> PromptContext:
        """Trả về `PromptContext` đã nén gọn bằng chứng RAG."""
        compressed_evidences = self.compress_evidence_items(context.evidence_items)
        return PromptContext(
            patient_summary=context.patient_summary,
            rule_prediction=context.rule_prediction,
            consistency=context.consistency,
            evidence_items=compressed_evidences,
            allowed_citations=context.allowed_citations,
            user_question=context.user_question,
        )
