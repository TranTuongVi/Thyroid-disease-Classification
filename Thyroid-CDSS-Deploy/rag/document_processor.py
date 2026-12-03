"""Bộ xử lý và chuẩn hóa tài liệu đầu vào cho kho tri thức RAG.

Hỗ trợ đọc các định dạng `.md`, `.json`, `.txt`, `.names`, trích xuất metadata
chuẩn hóa và chuẩn bị bản sao sạch của 6 tài liệu dự án vào `rag/documents/project_docs/`
mà không làm thay đổi bất kỳ file gốc nào.
"""

from __future__ import annotations

import json
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from rag.config import PROJECT_ROOT_DIR, RAG_ROOT_DIR

SUPPORTED_EXTENSIONS = {".md", ".json", ".txt", ".names"}

_RULE_ID_PATTERN = re.compile(r"\bRule\s*#?\s*([1-9])\b", re.IGNORECASE)
_DOI_PATTERN = re.compile(r"10\.\d{4,9}/[-._;()/:A-Za-z0-9]+")
_URL_PATTERN = re.compile(r"https?://[^\s\)\]>\"'`]+")

_TARGET_CLASSES = ("primary", "compensated", "secondary", "negative")
_CORE_ATTRIBUTES = ("TSH", "TT4", "T3", "T4U", "FTI", "thyroid surgery", "on thyroxine")

# Danh sách 6 tài liệu dự án được phê duyệt đưa vào project_docs/
PROJECT_DOC_RELATIVE_PATHS: tuple[str, ...] = (
    "rule_based/c5_original_rules.json",
    "rule_based/feature_mapping.json",
    "rule_based/README.md",
    "data/allhypo.names",
    "references/SOURCES.md",
    "rule_based/orchestration/decision_brief.md",
)


@dataclass(frozen=True)
class ProcessedDocument:
    """Tài liệu đã chuẩn hóa nội dung văn bản và metadata cho bước chunking."""

    source_document: str
    source_path: str
    source_type: str
    content: str
    section: str = "General"
    category: str = "documentation"
    related_classes: list[str] = field(default_factory=list)
    related_attributes: list[str] = field(default_factory=list)
    related_rule_ids: list[int] = field(default_factory=list)
    language: str = "en"
    citations: list[str] = field(default_factory=list)

    def to_metadata_dict(self) -> dict[str, Any]:
        """Xuất từ điển metadata chuẩn của tài liệu."""
        return {
            "source_document": self.source_document,
            "source_type": self.source_type,
            "section": self.section,
            "category": self.category,
            "related_classes": list(self.related_classes),
            "related_attributes": list(self.related_attributes),
            "related_rule_ids": list(self.related_rule_ids),
            "language": self.language,
            "citations": list(self.citations),
        }


class DocumentProcessor:
    """Đọc, chuẩn hóa văn bản và trích xuất metadata cho các loại tài liệu RAG."""

    @staticmethod
    def _format_c5_rules_json(data: dict[str, Any]) -> str:
        meta = data.get("ruleset_metadata", {})
        rules = data.get("rules", [])
        lines = [
            f"# {meta.get('name', 'C5.0 Ruleset')}",
            f"Origin: {meta.get('origin', '')}",
            f"Reference URL: {meta.get('reference_url', '')}",
            f"Generation Command: {meta.get('generation_command', '')}",
            f"Number of Rules: {meta.get('num_rules', len(rules))}",
            f"Default Class: {meta.get('default_class', 'negative')}",
            f"Required Attributes: {', '.join(meta.get('required_attributes', []))}",
            "",
            "## Rules",
        ]
        for rule in rules:
            rid = rule.get("rule_id")
            conds = " AND ".join(
                f"{c.get('attribute')} {c.get('operator')} {c.get('value')}"
                for c in rule.get("conditions", [])
            )
            lines.append(
                f"- Rule {rid}: IF {conds} THEN class = {rule.get('target_class')} "
                f"(confidence={rule.get('confidence')}, support={rule.get('support')}, "
                f"errors={rule.get('errors')}, lift={rule.get('lift')})"
            )
        return "\n".join(lines)

    @staticmethod
    def _format_generic_json(data: Any, indent: int = 0) -> str:
        lines: list[str] = []
        prefix = "  " * indent
        if isinstance(data, dict):
            for key, val in data.items():
                if isinstance(val, (dict, list)):
                    lines.append(f"{prefix}{key}:")
                    lines.append(DocumentProcessor._format_generic_json(val, indent + 1))
                else:
                    lines.append(f"{prefix}{key}: {val}")
        elif isinstance(data, list):
            for item in data:
                if isinstance(item, (dict, list)):
                    lines.append(f"{prefix}-")
                    lines.append(DocumentProcessor._format_generic_json(item, indent + 1))
                else:
                    lines.append(f"{prefix}- {item}")
        else:
            lines.append(f"{prefix}{data}")
        return "\n".join(lines)

    def _infer_category(self, filename: str, source_type: str) -> str:
        if source_type == "fact_sheet":
            return "clinical_guideline"
        lower = filename.lower()
        if "rule" in lower:
            return "rules"
        if "feature_mapping" in lower or lower.endswith(".names"):
            return "schema"
        if "source" in lower or "reference" in lower:
            return "reference"
        if "decision" in lower:
            return "decision_log"
        return "documentation"

    def _infer_language(self, text: str, source_type: str) -> str:
        if source_type == "fact_sheet":
            return "en"
        vi_markers = ("tiếng việt", "quy tắc", "dữ liệu", "chẩn đoán", "người nghiên cứu", "bệnh nhân")
        lower = text.lower()
        has_vi = any(m in lower for m in vi_markers)
        return "vi" if has_vi else "en"

    @staticmethod
    def extract_metadata_tags(text: str) -> tuple[list[str], list[str], list[int], list[str]]:
        lower = text.lower()
        classes = [c for c in _TARGET_CLASSES if re.search(rf"\b{re.escape(c)}\b", lower)]
        attrs = [
            a
            for a in _CORE_ATTRIBUTES
            if re.search(rf"\b{re.escape(a.lower())}\b", lower)
            or re.search(rf"\b{re.escape(a.lower().replace(' ', '_'))}\b", lower)
        ]
        rule_ids = sorted({int(m) for m in _RULE_ID_PATTERN.findall(text)})

        citations: list[str] = []
        for doi in _DOI_PATTERN.findall(text):
            cleaned = doi.rstrip(".,;)`'\"")
            if cleaned not in citations:
                citations.append(cleaned)
        for url in _URL_PATTERN.findall(text):
            cleaned = url.rstrip(".,;)`'\"")
            if cleaned not in citations:
                citations.append(cleaned)

        return classes, attrs, rule_ids, citations

    def _extract_metadata_tags(self, text: str) -> tuple[list[str], list[str], list[int], list[str]]:
        return self.extract_metadata_tags(text)

    def process_file(
        self,
        filepath: Path | str,
        source_type: str = "project_doc",
        category: Optional[str] = None,
    ) -> ProcessedDocument:
        """Đọc và chuẩn hóa một file tài liệu sang `ProcessedDocument`."""
        path = Path(filepath)
        if not path.exists():
            raise FileNotFoundError(f"Không tìm thấy tài liệu: {path}")

        suffix = path.suffix.lower()
        if suffix not in SUPPORTED_EXTENSIONS:
            raise ValueError(
                f"Định dạng file không được hỗ trợ: {suffix!r}. Hỗ trợ: {sorted(SUPPORTED_EXTENSIONS)}"
            )

        raw_text = path.read_text(encoding="utf-8")
        if suffix == ".json":
            parsed = json.loads(raw_text)
            if isinstance(parsed, dict) and "ruleset_metadata" in parsed and "rules" in parsed:
                content = self._format_c5_rules_json(parsed)
            else:
                content = f"# {path.name}\n\n{self._format_generic_json(parsed)}"
        else:
            content = raw_text.strip()

        classes, attrs, rule_ids, citations = self._extract_metadata_tags(content)
        resolved_category = category or self._infer_category(path.name, source_type)
        language = self._infer_language(content, source_type)

        return ProcessedDocument(
            source_document=path.name,
            source_path=str(path),
            source_type=source_type,
            content=content,
            section="General",
            category=resolved_category,
            related_classes=classes,
            related_attributes=attrs,
            related_rule_ids=rule_ids,
            language=language,
            citations=citations,
        )

    def process_directory(
        self,
        directory: Path | str,
        source_type: str = "project_doc",
    ) -> list[ProcessedDocument]:
        """Xử lý toàn bộ các file hợp lệ trong thư mục (theo thứ tự tên file)."""
        dir_path = Path(directory)
        if not dir_path.exists():
            raise FileNotFoundError(f"Thư mục không tồn tại: {dir_path}")

        docs: list[ProcessedDocument] = []
        for path in sorted(dir_path.iterdir()):
            if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS:
                docs.append(self.process_file(path, source_type=source_type))
        return docs

    @staticmethod
    def prepare_project_docs(
        repo_root: Path | str | None = None,
        target_dir: Path | str | None = None,
    ) -> list[Path]:
        """Sao chép bản sạch 6 tài liệu dự án vào `rag/documents/project_docs/`."""
        root = Path(repo_root) if repo_root is not None else PROJECT_ROOT_DIR
        dest_dir = Path(target_dir) if target_dir is not None else RAG_ROOT_DIR / "documents" / "project_docs"
        dest_dir.mkdir(parents=True, exist_ok=True)

        copied_paths: list[Path] = []
        for rel_path in PROJECT_DOC_RELATIVE_PATHS:
            src = root / rel_path
            if not src.exists():
                raise FileNotFoundError(f"Thiếu tài liệu dự án nguồn: {src}")
            dst = dest_dir / src.name
            shutil.copy2(src, dst)
            copied_paths.append(dst)

        return copied_paths
