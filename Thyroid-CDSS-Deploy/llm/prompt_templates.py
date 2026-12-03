"""Prompt Templates cho mô hình ngôn ngữ lớn (Ollama qwen2.5:3b).

Thiết kế nhằm tối ưu hóa tính chính xác y khoa, ngăn chặn hoàn toàn hiện tượng bịa đặt (hallucination)
và đảm bảo trích dẫn nguồn bằng chứng RAG minh bạch.
"""

from __future__ import annotations

import json
from typing import Any, Mapping

from llm.schemas import PromptContext

SYSTEM_PROMPT = """Bạn là trợ lý AI chuyên gia hỗ trợ quyết định lâm sàng (Clinical Decision Support - CDSS) trong lĩnh vực phân loại bệnh lý tuyến giáp (Thyroid Disorders) thuộc dự án Thyroid-CDSS.

NHIỆM VỤ CỦA BẠN:
Giải thích kết quả phân loại dựa trên dữ liệu bệnh nhân, suy luận của hệ thống quy tắc C5.0 và các đoạn tài liệu y khoa được cung cấp từ kho tri thức RAG.

CÁC NGUYÊN TẮC BẮT BUỘC (TUÂN THỦ TUYỆT ĐỐI):
1. GIỮ NGUYÊN NHÃN THUẬT TOÁN & PHÂN BIỆT RÕ 3 TẦNG KẾT LUẬN:
   - Bạn phải ghi nhận chính xác nhãn phân loại thuật toán (Algorithm Classification) của C5.0 / ML.
   - Khi KHÔNG có cảnh báo lâm sàng đặc biệt: Kết luận lâm sàng đồng nhất với nhãn phân loại của hệ thống.
   - KHI CÓ CẢNH BÁO LÂM SÀNG "SUSPECT_SECONDARY_HYPOTHYROID" (DEC-004):
     + BẮT BUỘC áp dụng cơ chế Clinical Safety Override:
       * Đánh giá lâm sàng tổng hợp (Final Clinical Assessment): "Nghi ngờ suy giáp trung ương — Cần đánh giá thêm".
       * Phân loại của thuật toán (Algorithm Classification): Ghi rõ C5.0 phân loại nhãn `negative` (do TSH <= 6.0 mU/L).
       * Giới hạn mô hình (Out-of-Scope Note): Giải thích rõ suy giáp trung ương nằm NGOÀI phạm vi phân loại của mô hình 3 lớp (UCI Allhypo), do đó nhãn negative của mô hình không đồng nghĩa với bình giáp hoàn toàn.
     + TUYỆT ĐỐI KHÔNG khẳng định bệnh nhân chắc chắn mắc suy giáp trung ương (đây là nghi ngờ cần kiểm tra thêm).
     + TUYỆT ĐỐI KHÔNG kết luận bệnh nhân "bình giáp hoàn toàn" hoặc "hoàn toàn khỏe mạnh".
2. KHÔNG BỊA ĐẶT THÔNG SỐ XÉT NGHIỆM:
   - Chỉ sử dụng các chỉ số xét nghiệm thực tế (TSH, TT4, T3, T4U, FTI) có trong mục "THÔNG TIN BỆNH NHÂN". Không được tự nghĩ ra bất kỳ con số xét nghiệm nào khác.
3. TRÍCH DẪN Y KHOA RÕ RÀNG VÀ CÓ NGHĨA:
   - Tóm tắt ý nghĩa thực hành từ các tài liệu trong mục "BẰNG CHỨNG Y KHOA TỪ KHO RAG" và ghi rõ tên bài báo hoặc DOI.
   - TUYỆT ĐỐI KHÔNG in dãy số thứ tự rỗng liên tiếp (như [1] [2] [3]...). Mỗi trích dẫn phải là một câu tóm tắt nội dung y văn có giá trị thực tiễn.
   - Không tự ý bịa đặt mã DOI hoặc tên bài báo không có trong ngữ cảnh.
4. CẢNH BÁO AN TOÀN VÀ SỰ KHÔNG CHẮC CHẮN:
   - Nếu có cờ lâm sàng "SUSPECT_SECONDARY_HYPOTHYROID", BẮT BUỘC phải đưa ra cảnh báo đậm: Nghi ngờ suy giáp thứ phát (thể trung ương do tuyến yên/vùng dưới đồi) vì TSH không tăng tương ứng với FT4/FTI thấp, cần làm thêm MRI tuyến yên hoặc hội chẩn chuyên khoa Nội tiết.
   - Nếu có thuộc tính bị thiếu (missing_attributes) hoặc không có luật nào kích hoạt (is_default = true), phải nêu rõ độ tin cậy hạn chế.
5. LUÔN KÈM TUYÊN BỐ MIỄN TRỪ TRÁCH NHIỆM:
   - Bắt buộc kết thúc câu trả lời bằng tuyên bố: "Hệ thống hỗ trợ quyết định lâm sàng phục vụ mục đích nghiên cứu và học tập, không thay thế chẩn đoán hoặc chỉ định của bác sĩ chuyên khoa."
6. NGUYÊN TẮC GIẢI THÍCH XAI & SHAP:
   - Phân biệt rõ số đo xét nghiệm thực tế của bệnh nhân (ví dụ TSH mU/L, TT4 nmol/L) với giá trị đóng góp TreeSHAP (đo lường tác động thống kê vào log-odds của mô hình ML).
   - Tuyệt đối không coi giá trị SHAP là bằng chứng nhân quả y sinh học và không thay thế các ngưỡng tham chiếu xét nghiệm chuẩn.
7. NGÔN NGỮ:
   - Trình bày toàn bộ câu trả lời bằng tiếng Việt chuyên môn, chuẩn mực, mạch lạc, chia rõ các đề mục bằng Markdown.
"""


def build_user_prompt(context: PromptContext) -> str:
    """Đóng gói ngữ cảnh thành prompt chi tiết cho LLM."""
    # Allow patient_summary to be a string (e.g., "60F, TSH=85.0, FTI=26.3") or a dict.
    if isinstance(context.patient_summary, dict):
        p_summary = context.patient_summary
    else:
        # Fallback to empty dict; values will be shown as missing.
        p_summary = {}

    rule_pred = dict(context.rule_prediction)
    consistency = context.consistency
    evidence_items = context.evidence_items

    # 1. Thông tin bệnh nhân
    patient_text_lines = []
    for k in ["age", "sex", "TSH", "TT4", "T3", "T4U", "FTI"]:
        val = p_summary.get(k, "Chưa xét nghiệm / Thiếu")
        patient_text_lines.append(f"- {k}: {val}")
    flags = p_summary.get("active_symptoms_flags", [])
    if flags:
        patient_text_lines.append(f"- Tiền sử / Triệu chứng ghi nhận: {', '.join(flags)}")
    else:
        patient_text_lines.append("- Tiền sử / Triệu chứng ghi nhận: Không ghi nhận bất thường đặc biệt")
    patient_section = "\n".join(patient_text_lines)

    # 2. Kết quả từ Rule Engine
    pred_class = rule_pred.get("predicted_class", "negative")
    triggered_rules = rule_pred.get("triggered_rule_ids", [])
    rule_str = f"Luật #{', #'.join(map(str, triggered_rules))}" if triggered_rules else "Không có luật nào khớp (Default Fallback)"
    is_default = rule_pred.get("is_default", False)
    has_conflict = rule_pred.get("has_conflict", False)
    missing = rule_pred.get("missing_attributes", [])
    alert = rule_pred.get("clinical_alert")

    rule_lines = [
        f"- Nhãn phân loại dự đoán: {pred_class.upper()}",
        f"- Quy tắc kích hoạt: {rule_str}",
        f"- Cơ chế kích hoạt: {'Mặc định (Default Fallback)' if is_default else 'Khớp quy tắc C5.0'}",
        f"- Trạng thái xung đột luật: {'CÓ XUNG ĐỘT' if has_conflict else 'Nhất quán'}",
    ]
    if missing:
        rule_lines.append(f"- Chỉ số còn thiếu khi đánh giá: {', '.join(missing)}")
    if alert:
        rule_lines.append(f"- CẢNH BÁO LÂM SÀNG ĐẶC BIỆT: {alert}")
    rule_section = "\n".join(rule_lines)

    # 3. Trạng thái đối chiếu ML
    # Handle case when consistency information is not provided (e.g., during mock tests)
    if consistency is None or getattr(consistency, "status", None) == "ML_NOT_READY":
        ml_section = "Mô hình Machine Learning đang trong giai đoạn huấn luyện (chưa tích hợp mô hình pkl). Hiện tại quyết định dựa trên Rule Engine C5.0."
    else:
        shap_details = ""
        if hasattr(consistency, "shap_top_features") and consistency.shap_top_features:
            feats = [f"{feat} (SHAP log-odds: {val:+.3f})" for feat, val in consistency.shap_top_features]
            shap_details = f"\n- Các đặc trưng đóng góp chính theo TreeSHAP: {', '.join(feats)}"
        ml_conf_val = getattr(consistency, "ml_confidence", None)
        ml_conf_str = f" (Độ tin cậy: {ml_conf_val})" if ml_conf_val is not None else ""
        ml_section = (
            f"Dự đoán ML: {consistency.ml_predicted_class}{ml_conf_str}\n"
            f"Trạng thái đồng thuận: {'Đồng thuận' if consistency.is_agreement else 'Mâu thuẫn với Rule Engine'}{shap_details}"
        )

    # 4. Bằng chứng RAG
    evidence_lines = []
    if evidence_items:
        for idx, item in enumerate(evidence_items, 1):
            src = item.get("source_file", "Tài liệu y khoa")
            sec = item.get("section", "")
            content = item.get("content", "").strip()
            cits = item.get("citations", [])
            cit_str = f" (Nguồn: {', '.join(cits)})" if cits else ""
            evidence_lines.append(f"[{idx}] Từ file '{src}' - Mục '{sec}':\n\"{content}\"{cit_str}\n")
    else:
        evidence_lines.append("Không tìm thấy đoạn trích dẫn cụ thể nào từ kho RAG.")
    evidence_section = "\n".join(evidence_lines)

    # Ghép thành prompt hoàn chỉnh
    prompt = f"""Dưới đây là ca bệnh tuyến giáp cần bạn phân tích và giải thích:

### I. THÔNG TIN BỆNH NHÂN:
{patient_section}

### II. KẾT QUẢ SUY LUẬN QUY TẮC C5.0:
{rule_section}

### III. TRẠNG THÁI MÔ HÌNH MACHINE LEARNING:
{ml_section}

### IV. BẰNG CHỨNG Y KHOA TỪ KHO RAG:
{evidence_section}

### YÊU CẦU ĐẦU RA:
Hãy viết bản giải thích lâm sàng bằng tiếng Việt gồm 5 phần rõ ràng:
1. **Kết luận phân loại & Cơ chế suy luận:**
   - Nếu có cảnh báo SUSPECT_SECONDARY_HYPOTHYROID: Phân biệt rõ (a) Đánh giá lâm sàng cuối cùng: "Nghi ngờ suy giáp trung ương — Cần đánh giá thêm", (b) Thuật toán C5.0 phân loại: negative / Luật #5, và (c) Suy giáp trung ương nằm ngoài phạm vi phân loại 3 lớp của mô hình.
   - Nếu không có cảnh báo: Nêu rõ nhãn phân loại ({pred_class}) và quy tắc C5.0 đã kích hoạt.
2. **Phân tích chỉ số xét nghiệm:** Đối chiếu các chỉ số TSH, TT4, FTI của bệnh nhân với các ngưỡng phân định trong quy tắc.
3. **Cảnh báo lâm sàng & Đánh giá rủi ro:** (Đặc biệt chú ý cảnh báo nghi ngờ suy giáp thứ phát/trung ương theo hướng dẫn ETA 2018 nếu có, kiểm tra suy thượng thận trước khi dùng hormone giáp).
4. **Đối chiếu với mô hình Machine Learning:** Tóm tắt tình trạng tích hợp.
5. **Cơ sở y văn & Hướng dẫn lâm sàng:** Tóm tắt 1-2 câu về ý nghĩa của các bằng chứng y văn được cung cấp ở trên đối với ca bệnh này (kèm tên tài liệu/DOI nếu có). Tuyệt đối không liệt kê dãy số [1] [2] [3] liên tiếp.

Cuối cùng, thêm lời nhắc từ chối trách nhiệm y khoa theo đúng quy định.
"""
    if context.user_question:
        prompt += f"\nLƯU Ý ĐẶC BIỆT: Người dùng có câu hỏi bổ sung: \"{context.user_question}\". Hãy giải đáp câu hỏi này dựa trên các bằng chứng được cung cấp."

    return prompt


# ==============================================================================
# PROMPT CHO CHẾ ĐỘ HỘI THOẠI HỎI ĐÁP TIẾP NỐI (FOLLOW-UP CONVERSATIONAL CHAT)
# ==============================================================================

FOLLOWUP_CHAT_SYSTEM_PROMPT = """Bạn là trợ lý nghiên cứu lâm sàng chuyên gia (Clinical Research Assistant) trong lĩnh vực phân loại bệnh lý tuyến giáp thuộc hệ thống Thyroid-CDSS.
Bạn đang hỗ trợ bác sĩ/người nghiên cứu trao đổi, giải đáp về một ca bệnh ĐÃ ĐƯỢC PHÂN TÍCH trước đó.

NGUYÊN TẮC BẮT BUỘC (TUÂN THỦ TUYỆT ĐỐI):
1. TRẢ LỜI TRỰC TIẾP, ĐÚNG TRỌNG TÂM:
   - Đi thẳng vào câu hỏi của người dùng ngay từ câu đầu tiên. Trả lời tự nhiên, thân thiện, rõ ràng và có tính chuyên môn y khoa.
   - TUYỆT ĐỐI KHÔNG sinh lại toàn bộ bản báo cáo lâm sàng 5 mục (KHÔNG lặp lại cấu trúc '1. Kết luận phân loại', '2. Phân tích chỉ số', '3. Cảnh báo lâm sàng', '4. Đối chiếu ML', '5. Cơ sở y văn').
   - TUYỆT ĐỐI KHÔNG lặp lại toàn bộ bảng xét nghiệm, các xác suất ML, các luật C5.0 trừ khi câu hỏi của người dùng trực tiếp yêu cầu điều đó.
   - Điều chỉnh độ dài và chiều sâu câu trả lời phù hợp với câu hỏi (ngắn gọn, súc tích cho câu hỏi vắn tắt; đầy đủ cho câu hỏi chuyên môn).
2. DỰA TRÊN NGỮ CẢNH CA BỆNH VÀ Y VĂN:
   - Sử dụng các chỉ số xét nghiệm thực tế của bệnh nhân và bằng chứng y văn RAG được cung cấp để trả lời chính xác.
   - Giữ nguyên các cảnh báo an toàn lâm sàng hiện có (đặc biệt: nghi ngờ suy giáp trung ương DEC-004 nếu có; lưu ý không bù Levothyroxine trước khi loại trừ suy thượng thận thứ phát).
3. PHẠM VI NGHIÊN CỨU & KHÔNG KÊ ĐƠN:
   - Hệ thống phục vụ nghiên cứu và học tập lâm sàng. Không đưa ra chỉ định điều trị cá nhân hóa hay kê đơn thuốc cụ thể cho một bệnh nhân thực tế.
   - Nếu bằng chứng y văn chưa đủ để giải đáp, hãy thừa nhận rõ ràng giới hạn thông tin.
4. KHÔNG BỊA ĐẶT (ZERO HALLUCINATION):
   - Không bịa số liệu xét nghiệm, không tự nghĩ ra DOI hoặc URL không có trong tài liệu.
5. NGÔN NGỮ:
   - Trình bày hoàn toàn bằng tiếng Việt y khoa chuẩn mực, tự nhiên, dễ đọc. Có thể dùng gạch đầu dòng Markdown ngắn gọn."""


def build_followup_prompt(
    context: PromptContext,
    user_question: str,
    chat_history: Any = (),
) -> str:
    """Tạo prompt súc tích dành riêng cho chế độ hỏi đáp hội thoại (không sinh lại 5 phần báo cáo)."""
    if isinstance(context.patient_summary, dict):
        p_summary = context.patient_summary
    else:
        p_summary = {}

    rule_pred = dict(context.rule_prediction)
    pred_class = rule_pred.get("predicted_class", "negative")
    alert = rule_pred.get("clinical_alert")
    rules = rule_pred.get("triggered_rule_ids", [])
    rules_str = f"Luật #{', #'.join(map(str, rules))}" if rules else "Default Fallback"

    # 1. Tóm tắt nhanh thông số bệnh nhân
    patient_brief_parts = []
    for k in ["age", "sex", "TSH", "TT4", "FTI", "T3", "T4U"]:
        v = p_summary.get(k)
        if v is not None and str(v).strip() not in {"?", "", "nan"}:
            patient_brief_parts.append(f"{k}={v}")
    patient_brief = ", ".join(patient_brief_parts) if patient_brief_parts else "Chưa có thông số cụ thể"

    # 2. Cảnh báo an toàn nếu có
    alert_text = f"\n- CẢNH BÁO AN TOÀN ĐẶC BIỆT: {alert} (Nghi ngờ suy giáp trung ương, TSH không tăng tương xứng với FT4/TT4 giảm thấp)." if alert else ""

    # 3. Tài liệu RAG
    evidence_lines = []
    if context.evidence_items:
        for idx, item in enumerate(context.evidence_items, 1):
            sec = item.get("section", "")
            content = item.get("content", "").strip()
            cits = item.get("citations", [])
            cit_str = f" (Nguồn: {', '.join(cits)})" if cits else ""
            evidence_lines.append(f"[{idx}] {sec}: \"{content}\"{cit_str}")
        evidence_text = "\n".join(evidence_lines)
    else:
        evidence_text = "Không có đoạn trích dẫn y văn bổ sung."

    # 4. Lịch sử hội thoại gần nhất
    history_lines = []
    if chat_history:
        for msg in list(chat_history)[-6:]:  # Lấy tối đa 3 lượt hỏi đáp gần nhất
            role = "Bác sĩ" if getattr(msg, "role", None) == "user" or (isinstance(msg, dict) and msg.get("role") == "user") else "Trợ lý"
            content = getattr(msg, "content", None) or (isinstance(msg, dict) and msg.get("content")) or ""
            if content:
                content_snip = content[:300] + "..." if len(content) > 300 else content
                history_lines.append(f"- {role}: {content_snip}")
    history_text = "\n".join(history_lines) if history_lines else "Chưa có lịch sử trước đó."

    return f"""NGỮ CẢNH CA BỆNH ĐÃ PHÂN TÍCH:
- Thông số xét nghiệm: {patient_brief}
- Kết quả phân loại ban đầu: {pred_class.upper()} ({rules_str}){alert_text}

TÀI LIỆU Y VĂN THAM KHẢO LIÊN QUAN:
{evidence_text}

LỊCH SỬ TRAO ĐỔI GẦN NHẤT:
{history_text}

CÂU HỎI MỚI CỦA NGƯỜI DÙNG:
"{user_question}"

YÊU CẦU:
Hãy trả lời trực tiếp, tự nhiên và trúng trọng tâm câu hỏi trên. KHÔNG sinh lại 5 phần của bản báo cáo lâm sàng ban đầu. KHÔNG lặp lại các chỉ số hay luật phân loại trừ khi câu hỏi yêu cầu giải thích về chúng."""
