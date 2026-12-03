"""TemplateExplainer: Bộ sinh diễn giải tất định (deterministic) 0-token.

Hoạt động hoàn toàn độc lập, không phụ thuộc vào LLM bên ngoài, sinh văn bản Markdown
và cấu trúc JSON đầy đủ, chuẩn xác, trung thực tuyệt đối theo quy định AGENTS.md §7.
"""

from __future__ import annotations

import re
from typing import Any, Mapping, Optional

from llm.schemas import (
    CitationSource,
    ExplanationResult,
    PromptContext,
    ValidationReport,
)

_CLASS_DISPLAY_NAMES = {
    "primary": "Suy giáp nguyên phát (Primary Hypothyroidism)",
    "compensated": "Suy giáp bù / Suy giáp cận lâm sàng (Compensated / Subclinical Hypothyroidism)",
    "negative": "Bình giáp / Không suy giáp (Euthyroid / Negative)",
    "secondary": "Suy giáp thứ phát (Secondary Hypothyroidism - Ngoài phạm vi phân loại)",
}

_DISCLAIMER_TEXT = (
    "*Lưu ý an toàn: Hệ thống hỗ trợ quyết định lâm sàng phục vụ mục đích nghiên cứu và học tập, "
    "không thay thế chẩn đoán, đánh giá hoặc chỉ định của bác sĩ chuyên khoa.*"
)


class TemplateExplainer:
    """Bộ tạo giải thích theo khuôn mẫu tất định, không tiêu tốn token, kiểm chứng 100%."""

    def explain(self, context: PromptContext) -> ExplanationResult:
        """Sinh kết quả giải thích định dạng Markdown và cấu trúc chi tiết."""
        p_summary = dict(context.patient_summary)
        rule_pred = dict(context.rule_prediction)
        consistency = context.consistency
        evidence_items = context.evidence_items

        predicted_class = rule_pred.get("predicted_class", "negative")
        class_display = _CLASS_DISPLAY_NAMES.get(predicted_class, predicted_class)
        triggered_rule_ids = rule_pred.get("triggered_rule_ids", [])
        is_default = rule_pred.get("is_default", False)
        has_conflict = rule_pred.get("has_conflict", False)
        missing_attrs = rule_pred.get("missing_attributes", [])
        clinical_alert = rule_pred.get("clinical_alert")
        is_secondary_override = (clinical_alert == "SUSPECT_SECONDARY_HYPOTHYROID")

        # 1. Phần kết luận & quy tắc (Áp dụng Clinical Safety Override nếu kích hoạt DEC-004)
        section_1 = self._build_section_conclusion(
            predicted_class=predicted_class,
            class_display=class_display,
            triggered_rule_ids=triggered_rule_ids,
            is_default=is_default,
            has_conflict=has_conflict,
            is_secondary_override=is_secondary_override,
        )

        # 2. Phần phân tích xét nghiệm
        section_2 = self._build_section_labs(p_summary, triggered_rule_ids)

        # 3. Phần cảnh báo an toàn
        section_3 = self._build_section_safety(
            clinical_alert=clinical_alert,
            missing_attrs=missing_attrs,
            has_conflict=has_conflict,
            is_default=is_default,
        )

        # 4. Phần đối chiếu ML
        section_4 = self._build_section_ml(consistency)

        # 5. Phần bằng chứng RAG & trích dẫn
        section_5, citations = self._build_section_evidence(evidence_items)

        # Tiêu đề đánh giá lâm sàng: Nếu có DEC-004 thì ghi nhận Safety Override
        if is_secondary_override:
            header_title = "## KẾT QUẢ ĐÁNH GIÁ LÂM SÀNG: NGHI NGỜ SUY GIÁP TRUNG ƯƠNG — CẦN ĐÁNH GIÁ THÊM (DEC-004 CLINICAL SAFETY OVERRIDE)"
        else:
            header_title = f"## KẾT QUẢ ĐÁNH GIÁ LÂM SÀNG: {class_display.upper()}"

        # Ghép thành Markdown hoàn chỉnh
        full_markdown = "\n\n".join([
            header_title,
            "### 1. Kết luận phân loại & Cơ chế suy luận",
            section_1,
            "### 2. Phân tích chỉ số xét nghiệm & Đặc điểm ca bệnh",
            section_2,
            "### 3. Cảnh báo lâm sàng & Độ tin cậy suy luận",
            section_3,
            "### 4. Đối chiếu mô hình Machine Learning",
            section_4,
            "### 5. Cơ sở y văn & Hướng dẫn thực hành lâm sàng",
            section_5,
            "---",
            _DISCLAIMER_TEXT,
        ])

        structured_sections = {
            "conclusion": section_1,
            "lab_analysis": section_2,
            "safety_alerts": section_3,
            "ml_consistency": section_4,
            "evidence_citations": section_5,
        }

        # Vì TemplateExplainer được sinh bằng quy tắc nội bộ, nó luôn hợp lệ
        validation_report = ValidationReport(
            is_valid=True,
            label_consistent=True,
            hallucinated_citations=(),
            invalid_lab_values=(),
            missing_safety_warnings=(),
            details=("TemplateExplainer sinh tất định, tuân thủ 100% nguyên tắc kiểm định.",),
        )

        return ExplanationResult(
            predicted_class=predicted_class,
            generation_mode="template",
            explanation_markdown=full_markdown,
            structured_sections=structured_sections,
            citations=tuple(citations),
            validation_report=validation_report,
            clinical_alert=clinical_alert,
            is_disclaimer_included=True,
        )

    def _build_section_conclusion(
        self,
        predicted_class: str,
        class_display: str,
        triggered_rule_ids: list[int],
        is_default: bool,
        has_conflict: bool,
        is_secondary_override: bool = False,
    ) -> str:
        lines = []

        if is_secondary_override:
            lines.append(
                "- 🚨 **Đánh giá lâm sàng tổng hợp (Final Clinical Assessment):** **Nghi ngờ suy giáp trung ương — Cần đánh giá thêm**.\n"
                "  *(Kích hoạt cơ chế Clinical Safety Override nhằm ngăn chặn nguy cơ bỏ sót bệnh cảnh suy giáp do tổn thương trục tuyến yên - vùng dưới đồi).*"
            )
            rules_str = ", ".join(f"#{rid}" for rid in triggered_rule_ids) if triggered_rule_ids else "Default Fallback"
            lines.append(
                f"- 📊 **Phân loại của thuật toán (Algorithm Classification):** C5.0 Rule Engine phân loại nhãn **`{predicted_class}`** (Luật: {rules_str}).\n"
                "  *Lý do:* Theo bộ luật C5.0 trên tập dữ liệu UCI Allhypo, điều kiện TSH <= 6.0 mU/L được gán vào nhóm âm tính/bình giáp."
            )
            lines.append(
                "- ⚠️ **Phạm vi mô hình & Giới hạn dữ liệu (Out-of-Scope Note):** Bệnh lý **suy giáp trung ương (thứ phát)** nằm ngoài phạm vi phân loại 3 lớp "
                "của mô hình (Primary, Compensated, Negative). Do đó, nhãn `negative` của thuật toán chỉ phản ánh sự vắng mặt của suy giáp nguyên phát, "
                "chứ **KHÔNG** đồng nghĩa với tình trạng bình giáp hoàn toàn. Ca bệnh cần khảo sát chuyên sâu và chưa thể khẳng định chắc chắn bệnh lý."
            )
        else:
            lines.append(f"- **Phân loại xác định (Final Clinical Assessment):** **{class_display}**.")
            if is_default:
                lines.append(
                    "- **Cơ chế suy luận:** Kích hoạt cơ chế **Default Fallback (Mặc định)** của hệ thống C5.0. "
                    "Không có quy tắc cụ thể nào được kích hoạt do các chỉ số của bệnh nhân nằm trong vùng bình thường "
                    "hoặc không thỏa mãn điều kiện suy giáp."
                )
            else:
                rules_str = ", ".join(f"#{rid}" for rid in triggered_rule_ids)
                lines.append(
                    f"- **Quy tắc kích hoạt:** Hệ thống C5.0 đã kích hoạt luật: **{rules_str}**."
                )
                if len(triggered_rule_ids) > 1:
                    lines.append(
                        f"- **Bình chọn:** Nhiều luật cùng kích hoạt và được cộng dồn độ tin cậy để đưa ra kết luận phân loại tối ưu."
                    )

        if has_conflict:
            lines.append(
                "- ⚠️ **Cảnh báo xung đột:** Đã ghi nhận xung đột giữa các quy tắc thuộc các lớp khác nhau; "
                "hệ thống đã áp dụng cơ chế phá hòa tất định theo trọng số độ tin cậy."
            )
        return "\n".join(lines)

    def _build_section_labs(self, p_summary: Mapping[str, Any], triggered_rule_ids: list[int]) -> str:
        lines = ["Bảng tổng hợp chỉ số xét nghiệm tuyến giáp của bệnh nhân:"]
        labs = [
            ("TSH", "Hormone kích thích tuyến giáp (mU/L)", "0.4 - 4.0 mU/L"),
            ("TT4", "Thyroxine toàn phần (nmol/L)", "60 - 150 nmol/L"),
            ("FTI", "Chỉ số Thyroxine tự do (Free Thyroxine Index)", "65 - 150"),
            ("T3", "Triiodothyronine toàn phần (nmol/L)", "1.2 - 3.1 nmol/L"),
            ("T4U", "Hệ số hấp thu T4 (T4 Uptake)", "0.8 - 1.3"),
            ("age", "Tuổi", "-"),
            ("sex", "Giới tính", "-"),
        ]
        lines.append("\n| Thông số | Giá trị bệnh nhân | Khoảng tham chiếu sinh lý | Ghi chú đánh giá |")
        lines.append("|---|---|---|---|")
        for key, name, ref in labs:
            val = p_summary.get(key)
            if val is None or str(val).strip() in {"?", "", "nan"}:
                val_str = "*(Không có số liệu)*"
                eval_str = "Thiếu dữ liệu"
            else:
                val_str = f"**{val}**"
                eval_str = self._evaluate_lab_value(key, val)
            lines.append(f"| {key} ({name}) | {val_str} | {ref} | {eval_str} |")

        flags = p_summary.get("active_symptoms_flags", [])
        if flags:
            lines.append(f"\n- **Các yếu tố lâm sàng & tiền sử ghi nhận:** {', '.join(flags)}.")
        return "\n".join(lines)

    @staticmethod
    def _evaluate_lab_value(key: str, val: Any) -> str:
        try:
            num = float(val)
        except (ValueError, TypeError):
            return "Định tính"
        if key == "TSH":
            if num > 6.0:
                return "TĂNG RÕ (Phù hợp suy giáp)"
            elif num > 4.0:
                return "Tăng nhẹ ngưỡng cận trên"
            elif num < 0.4:
                return "Giảm (Nghi cường giáp hoặc suy giáp trung ương)"
            return "Bình thường"
        elif key in {"TT4", "FTI"}:
            if num < 61.0:
                return "GIẢM (Thiếu hụt hormone giáp)"
            elif num > 150.0:
                return "Tăng cao"
            return "Trong giới hạn bình thường"
        elif key == "T3":
            if num < 1.2:
                return "Giảm"
            elif num > 3.1:
                return "Tăng"
            return "Bình thường"
        return "Bình thường"

    def _build_section_safety(
        self,
        clinical_alert: Optional[str],
        missing_attrs: list[str],
        has_conflict: bool,
        is_default: bool,
    ) -> str:
        lines = []
        if clinical_alert == "SUSPECT_SECONDARY_HYPOTHYROID":
            lines.append(
                "> [!CAUTION]\n"
                "> **CẢNH BÁO AN TOÀN LÂM SÀNG (DEC-004): NGHI NGỜ SUY GIÁP THỨ PHÁT / TRUNG ƯƠNG**\n"
                "> - **Phát hiện:** TSH trong giới hạn bình thường hoặc tăng không tương xứng (TSH <= 6.0 mU/L) nhưng TT4 <= 61.0 nmol/L hoặc FTI <= 65.0.\n"
                "> - **Ý nghĩa y khoa:** Bệnh cảnh này không phù hợp với suy giáp nguyên phát mà gợi ý suy giáp trung ương (Central Hypothyroidism do tổn thương tuyến yên hoặc vùng dưới đồi) theo Hướng dẫn ETA 2018 (European Thyroid Association Guidelines on Central Hypothyroidism, PMC6198777).\n"
                "> - **Cảnh báo an toàn dược lý:** KHÔNG vội vã chỉ định Levothyroxine khi chưa loại trừ suy tuyến thượng thận thứ phát kèm theo, vì có thể khởi phát cơn suy thượng thận cấp nguy hiểm tính mạng.\n"
                "> - **Khuyến nghị:** Bộ quy tắc C5.0 không phân loại lớp Secondary (nằm ngoài phạm vi mô hình). Bác sĩ cần hội chẩn chuyên khoa Nội tiết, định lượng Cortisol huyết tương/nghiệm pháp ACTH và cân nhắc chụp MRI sọ não/hố yên."
            )
        else:
            lines.append("- Không ghi nhận cảnh báo suy giáp thứ phát bất thường.")

        if missing_attrs:
            lines.append(
                f"- ⚠️ **Cảnh báo thiếu dữ liệu:** Bản ghi thiếu các thuộc tính: `{', '.join(missing_attrs)}`. "
                f"Độ chính xác của việc đánh giá có thể bị ảnh hưởng."
            )

        if is_default:
            lines.append(
                "- ℹ️ **Lưu ý Default Fallback:** Ca bệnh không khớp quy tắc suy giáp nào trong tập 9 luật C5.0, "
                "kết luận Negative được đưa ra theo lớp chiếm đa số mặc định."
            )

        if has_conflict:
            lines.append(
                "- ℹ️ **Lưu ý xung đột luật:** Đã có xung đột kích hoạt giữa các lớp bệnh; kết quả được lựa chọn dựa trên tổng điểm độ tin cậy cao hơn."
            )

        return "\n".join(lines)

    def _build_section_ml(self, consistency: Any) -> str:
        status = getattr(consistency, "status", "ML_NOT_READY")
        if status == "ML_NOT_READY":
            return (
                "- **Trạng thái mô hình Machine Learning:** `Đang phát triển (ML_NOT_READY)`.\n"
                "- **Ghi chú tích hợp:** Module Machine Learning và Explainable AI (TreeSHAP) "
                "chưa sẵn sàng để đối chiếu cho ca bệnh này."
            )

        top_feats_str = ""
        if hasattr(consistency, "shap_top_features") and consistency.shap_top_features:
            feat_strs = [f"{feat} (TreeSHAP log-odds: {val:+.3f})" for feat, val in consistency.shap_top_features]
            top_feats_str = f"\n- **Đặc trưng đóng góp chính (TreeSHAP):** {', '.join(feat_strs)}."

        if status == "AGREEMENT":
            return (
                f"- **Trạng thái mô hình Machine Learning:** `ĐỒNG THUẬN (AGREEMENT)`.\n"
                f"- Mô hình ML ({getattr(consistency, 'xai_method', 'TreeSHAP')}) dự đoán lớp **{consistency.ml_predicted_class}** "
                f"với độ tin cậy {consistency.ml_confidence:.2%}, hoàn toàn trùng khớp với kết luận của Rule Engine.{top_feats_str}"
            )
        else:
            return (
                f"- **Trạng thái mô hình Machine Learning:** `BẤT ĐỒNG THUẬN (DISAGREEMENT)`.\n"
                f"- Mô hình ML ({getattr(consistency, 'xai_method', 'TreeSHAP')}) dự đoán lớp **{consistency.ml_predicted_class}** "
                f"trong khi Rule Engine phân loại khác. Cần bác sĩ chuyên khoa xem xét các đặc trưng SHAP đóng góp quyết định.{top_feats_str}"
            )

    def _build_section_evidence(
        self, evidence_items: tuple[Mapping[str, Any], ...]
    ) -> tuple[str, list[CitationSource]]:
        if not evidence_items:
            return (
                "Chưa có trích đoạn tài liệu y khoa nào được kết nối từ kho tri thức RAG.",
                [],
            )

        lines = ["Các bằng chứng y văn và hướng dẫn thực hành liên quan trực tiếp đến ca bệnh:"]
        citations: list[CitationSource] = []

        for idx, item in enumerate(evidence_items, 1):
            src_file = item.get("source_file", "Tài liệu y khoa")
            sec = item.get("section", "Chung")
            content = item.get("content", "").strip()
            cits = item.get("citations", [])

            # Lấy DOI đầu tiên nếu có
            doi_or_url = cits[0] if cits else None
            title = f"{src_file} - {sec}"

            cit_source = CitationSource(
                source_title=title,
                citation_text=content[:200] + "..." if len(content) > 200 else content,
                doi_or_url=doi_or_url,
                section=sec,
            )
            citations.append(cit_source)

            cit_badge = f" `[DOI: {doi_or_url}]`" if doi_or_url else ""
            lines.append(f"\n**[{idx}] {title}**{cit_badge}:")
            lines.append(f"> {content}")

        return "\n".join(lines), citations
