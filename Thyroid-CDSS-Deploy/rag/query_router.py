"""Bộ định tuyến truy vấn (Query Router) tự động trích xuất bộ lọc metadata.

Chỉ suy luận thêm bộ lọc khi người gọi chưa truyền tường minh (`None`), và
tránh khóa `predicted_class` vào 1 lớp khi câu hỏi đang so sánh >= 2 lớp.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional, Sequence

_SINGLE_RULE_PATTERN = re.compile(r"\b(?:rule|luật)\s*#?\s*([1-9])\b", re.IGNORECASE)

_CLASS_PATTERNS: dict[str, re.Pattern[str]] = {
    "primary": re.compile(r"\bprimary\b", re.IGNORECASE),
    "compensated": re.compile(r"\b(?:compensated|subclinical)\b", re.IGNORECASE),
    "secondary": re.compile(r"\bsecondary\b", re.IGNORECASE),
    "negative": re.compile(r"\bnegative\b", re.IGNORECASE),
}


@dataclass(frozen=True)
class RoutedQuery:
    """Kết quả định tuyến truy vấn kèm các bộ lọc đã hợp nhất."""

    query: str
    rule_ids: Optional[list[int]]
    predicted_class: Optional[str]
    category: Optional[str]
    include_references: bool
    inferred_rule_ids: list[int] = field(default_factory=list)
    inferred_class: Optional[str] = None


class QueryRouter:
    """Phân tích câu truy vấn để suy luận `rule_ids` và `predicted_class` an toàn."""

    @staticmethod
    def _infer_rule_ids(query: str) -> list[int]:
        return sorted({int(m) for m in _SINGLE_RULE_PATTERN.findall(query)})

    @staticmethod
    def _infer_single_class(query: str) -> Optional[str]:
        mentioned = [cls for cls, pat in _CLASS_PATTERNS.items() if pat.search(query)]
        # Chỉ khóa vào 1 lớp khi câu hỏi nhắc duy nhất 1 lớp bệnh lý (không so sánh >= 2 lớp)
        if len(mentioned) == 1 and mentioned[0] in {"primary", "compensated", "secondary"}:
            return mentioned[0]
        return None

    def route(
        self,
        query: str,
        rule_ids: Optional[Sequence[int]] = None,
        predicted_class: Optional[str] = None,
        category: Optional[str] = None,
        include_references: bool = False,
    ) -> RoutedQuery:
        """Định tuyến truy vấn; giữ nguyên mọi bộ lọc đã được caller truyền tường minh."""
        inferred_rules = self._infer_rule_ids(query) if rule_ids is None else []
        inferred_cls = self._infer_single_class(query) if predicted_class is None else None

        final_rule_ids: Optional[list[int]]
        if rule_ids is not None:
            final_rule_ids = [int(r) for r in rule_ids]
        elif inferred_rules:
            final_rule_ids = inferred_rules
        else:
            final_rule_ids = None

        final_class = predicted_class if predicted_class is not None else inferred_cls

        return RoutedQuery(
            query=query,
            rule_ids=final_rule_ids,
            predicted_class=final_class,
            category=category,
            include_references=include_references,
            inferred_rule_ids=inferred_rules,
            inferred_class=inferred_cls,
        )
