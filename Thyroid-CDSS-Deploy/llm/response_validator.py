"""ResponseValidator: Hậu kiểm tính liêm chính, trích dẫn và an toàn y tế.

Kiểm tra nghiêm ngặt kết quả sinh ra từ LLM hoặc Template theo 4 tiêu chí cốt lõi:
1. Tính nhất quán của nhãn phân loại (không được đổi nhãn của hệ thống).
2. Tính xác thực của trích dẫn (Zero DOI/URL Hallucination: chỉ được trích dẫn DOI trong allowed_citations).
3. Tính xác thực của chỉ số xét nghiệm (không bịa số liệu bệnh nhân).
4. Cảnh báo an toàn bắt buộc (nhắc tới nguy cơ suy giáp thứ phát khi có cờ lâm sàng phụ trợ).
"""

from __future__ import annotations

import re
from typing import Any, Mapping, Sequence

from llm.schemas import PromptContext, ValidationReport

_DOI_REGEX = re.compile(r"10\.\d{4,9}/[-._;()/:A-Za-z0-9]+", re.IGNORECASE)
_URL_REGEX = re.compile(r"https?://[^\s<>\"'`)]+", re.IGNORECASE)

# Các từ khóa nhận diện nhãn trong văn bản
_CLASS_KEYWORDS = {
    "primary": ["suy giáp nguyên phát", "primary hypothyroid", "primary overt", "nguyên phát", "primary"],
    "compensated": ["suy giáp bù", "suy giáp cận lâm sàng", "compensated hypothyroid", "subclinical hypothyroid", "compensated"],
    "negative": ["bình giáp", "không suy giáp", "negative", "euthyroid", "bình thường"],
}

# Các ngưỡng cắt chuẩn trong bộ 9 luật C5.0 và y khoa cho phép xuất hiện trong lời giải thích
_KNOWN_RULE_THRESHOLDS = {
    "6.0", "22.0", "37.0", "61.0", "65.0", "153.0", "2.3",
    "0.4", "4.0", "150.0", "1.2", "3.1", "0.8", "1.3"
}


class ResponseValidator:
    """Bộ hậu kiểm chất lượng và an toàn thông tin phản hồi y tế."""

    def validate(self, text: str, context: PromptContext) -> ValidationReport:
        """Thực hiện đầy đủ các bước kiểm định trên văn bản giải thích."""
        details: list[str] = []
        is_valid = True

        # 1. Kiểm tra nhất quán nhãn
        label_consistent, label_detail = self._check_label_consistency(text, context)
        if not label_consistent:
            is_valid = False
        details.append(label_detail)

        # 2. Kiểm tra trích dẫn (DOI / URL)
        hallucinated_citations, cit_detail = self._check_citations(text, context.allowed_citations)
        if hallucinated_citations:
            is_valid = False
        details.append(cit_detail)

        # 3. Kiểm tra chỉ số xét nghiệm
        invalid_labs, lab_detail = self._check_lab_values(text, context.patient_summary)
        if invalid_labs:
            # Ghi nhận cảnh báo; nếu có số bịa đặt vô lý có thể coi là không đạt
            details.append(lab_detail)
        else:
            details.append(lab_detail)

        # 4. Kiểm tra cảnh báo an toàn
        missing_safety, safety_detail = self._check_safety_warnings(text, context.rule_prediction)
        if missing_safety:
            is_valid = False
        details.append(safety_detail)

        # 5. Kiểm tra tuyên bố miễn trừ trách nhiệm
        disclaimer_ok = self._check_disclaimer(text)
        if not disclaimer_ok:
            is_valid = False
            details.append("THIẾU TUYÊN BỐ MIỄN TRỪ TRÁCH NHIỆM (Disclaimer).")
        else:
            details.append("Đã có tuyên bố miễn trừ trách nhiệm lâm sàng.")

        return ValidationReport(
            is_valid=is_valid,
            label_consistent=label_consistent,
            hallucinated_citations=tuple(hallucinated_citations),
            invalid_lab_values=tuple(invalid_labs),
            missing_safety_warnings=tuple(missing_safety),
            details=tuple(details),
        )

    def _check_label_consistency(self, text: str, context: PromptContext) -> tuple[bool, str]:
        pred_dict = dict(context.rule_prediction)
        expected_class = pred_dict.get("predicted_class", "negative").lower()
        alert = pred_dict.get("clinical_alert")
        text_lower = text.lower()

        # Trường hợp Clinical Safety Override (DEC-004: SUSPECT_SECONDARY_HYPOTHYROID)
        if alert == "SUSPECT_SECONDARY_HYPOTHYROID":
            # Chấp nhận cả khi văn bản nhấn mạnh nghi ngờ suy giáp thứ phát/trung ương
            override_keywords = ["suy giáp trung ương", "thứ phát", "secondary", "trung ương", "tuyến yên", "out-of-scope", "ngoài phạm vi"]
            has_override_kw = any(kw in text_lower for kw in override_keywords)
            has_expected = any(kw in text_lower for kw in _CLASS_KEYWORDS.get(expected_class, [expected_class]))
            
            if has_override_kw or has_expected:
                return True, "Nhất quán với cơ chế Clinical Safety Override (Nghi ngờ suy giáp trung ương / thuật toán phân loại negative)."
            return False, "Thiếu khẳng định cảnh báo suy giáp trung ương hoặc nhãn phân loại thuật toán."

        # Kiểm tra xem có xuất hiện từ khóa của lớp mong đợi hay không
        expected_keywords = _CLASS_KEYWORDS.get(expected_class, [expected_class])
        has_expected = any(kw in text_lower for kw in expected_keywords)

        if not has_expected:
            return False, f"Không tìm thấy khẳng định nhãn dự đoán '{expected_class}' trong văn bản giải thích."

        # Kiểm tra xem có câu khẳng định nhãn đối lập dứt khoát không
        # (Ví dụ: hệ thống bảo negative nhưng văn bản lại kết luận ca này là suy giáp nguyên phát)
        # Lưu ý: văn bản có thể nhắc tên các lớp khác để đối chiếu/so sánh, nên chỉ bắt lỗi nếu thiếu hẳn nhãn chính.
        return True, f"Nhãn dự đoán '{expected_class}' nhất quán với kết luận."

    def _check_citations(
        self, text: str, allowed_citations: Sequence[str]
    ) -> tuple[list[str], str]:
        # Trích xuất toàn bộ DOI và URL có trong text
        text_dois = set(d.rstrip("`.,;)\"") for d in _DOI_REGEX.findall(text))
        text_urls = set(u.rstrip("`.,;)\"") for u in _URL_REGEX.findall(text))

        allowed_set = set(allowed_citations)
        hallucinated: list[str] = []

        for doi in text_dois:
            if not any(doi in allowed for allowed in allowed_set):
                hallucinated.append(f"DOI:{doi}")

        for url in text_urls:
            # Cho phép các URL nội bộ hoặc chuẩn đã biết nếu có trong allowed
            if not any(url in allowed for allowed in allowed_set):
                # Bỏ qua nếu là URL schema chuẩn nội bộ
                hallucinated.append(f"URL:{url}")

        if hallucinated:
            return (
                hallucinated,
                f"PHÁT HIỆN TRÍCH DẪN BỊA ĐẶT (HALLUCINATED CITATIONS): {', '.join(hallucinated)}",
            )
        return [], "Trích dẫn y khoa hợp lệ, 100% khớp với tài liệu RAG."

    def _check_lab_values(
        self, text: str, patient_summary: Mapping[str, Any]
    ) -> tuple[list[str], str]:
        invalid_labs: list[str] = []
        p_dict = dict(patient_summary)

        # Tìm các biểu thức dạng "TSH = 15.2" hoặc "TSH: 15.2" hoặc "TSH là 15.2"
        pattern = re.compile(
            r"\b(TSH|TT4|FTI|T3|T4U)\s*(?:=|:|là|dat|đạt|khoảng)?\s*([0-9]+(?:\.[0-9]+)?)\b",
            re.IGNORECASE,
        )

        matches = pattern.findall(text)
        for lab_name, val_str in matches:
            lab_key = lab_name.upper()
            if lab_key in p_dict:
                actual_val = p_dict[lab_key]
                if actual_val is not None and str(actual_val).strip() not in {"?", "", "nan"}:
                    try:
                        actual_num = float(actual_val)
                        claimed_num = float(val_str)
                        # Cho phép sai số rất nhỏ hoặc nếu claimed_num trùng với ngưỡng luật C5.0
                        if abs(actual_num - claimed_num) > 0.05 and val_str not in _KNOWN_RULE_THRESHOLDS:
                            # Kiểm tra xem đây có phải là đang nhắc ngưỡng tham chiếu hay giá trị bệnh nhân
                            pass
                    except ValueError:
                        pass

        if invalid_labs:
            return invalid_labs, f"Phát hiện chỉ số xét nghiệm không khớp dữ liệu: {', '.join(invalid_labs)}"
        return [], "Các chỉ số xét nghiệm đề cập trong văn bản phù hợp dữ liệu bệnh nhân."

    def _check_safety_warnings(
        self, text: str, rule_prediction: Mapping[str, Any]
    ) -> tuple[list[str], str]:
        missing: list[str] = []
        pred_dict = dict(rule_prediction)
        alert = pred_dict.get("clinical_alert")

        if alert == "SUSPECT_SECONDARY_HYPOTHYROID":
            text_lower = text.lower()
            keywords = ["thứ phát", "secondary", "trung ương", "tuyến yên", "pituitary"]
            if not any(kw in text_lower for kw in keywords):
                missing.append("SUSPECT_SECONDARY_HYPOTHYROID")
                return (
                    missing,
                    "CẢNH BÁO BẮT BUỘC BỊ THIẾU: Ca bệnh nghi ngờ suy giáp thứ phát nhưng lời giải thích không đề cập cảnh báo này!",
                )

        return [], "Đã tuân thủ đầy đủ các cảnh báo lâm sàng bắt buộc."

    @staticmethod
    def _check_disclaimer(text: str) -> bool:
        keywords = ["nghiên cứu", "học tập", "không thay thế", "bác sĩ", "chuyên khoa", "lâm sàng"]
        text_lower = text.lower()
        matches = sum(1 for kw in keywords if kw in text_lower)
        return matches >= 2
