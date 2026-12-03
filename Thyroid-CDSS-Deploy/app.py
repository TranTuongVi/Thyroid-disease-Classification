"""Ứng dụng Streamlit V2 cho hệ thống hỗ trợ quyết định lâm sàng Thyroid-CDSS."""

from __future__ import annotations

import uuid
from typing import Any

import streamlit as st

from backend.schemas import CDSSResponse, PatientInputRequest
from backend.service import CDSSService
from ui_helpers import (
    DEFAULT_PATIENT_VALUES,
    PRESET_PLACEHOLDER,
    QUICK_QUESTIONS,
    SAMPLE_CASES,
    get_custom_css,
    render_citations_html,
    render_dual_engine_html,
    render_empty_workspace_html,
    render_key_labs_html,
    render_override_banner_html,
    render_overview_brief_html,
    render_section_caption_html,
    render_section_header_html,
    render_shap_bipolar_html,
    render_standard_assessment_banner_html,
    render_topbar_html,
)

st.set_page_config(
    page_title="Thyroid-CDSS — Không gian Hỗ trợ Quyết định Lâm sàng",
    page_icon="🩺",
    layout="wide",
    initial_sidebar_state="collapsed",
)


@st.cache_resource(show_spinner="Đang khởi tạo mô hình Machine Learning, C5.0 và kho tri thức RAG...")
def get_cdss_service() -> CDSSService:
    """Khởi tạo và cache CDSSService duy nhất một lần xuyên suốt phiên chạy."""
    return CDSSService()


def _init_session_state() -> None:
    """Khởi tạo các giá trị mặc định trong st.session_state."""
    defaults: dict[str, Any] = {
        "preset_selector": PRESET_PLACEHOLDER,
        "inp_TSH": float(DEFAULT_PATIENT_VALUES["TSH"]),
        "inp_TT4": float(DEFAULT_PATIENT_VALUES["TT4"]),
        "inp_FTI": float(DEFAULT_PATIENT_VALUES["FTI"]),
        "inp_T3": float(DEFAULT_PATIENT_VALUES["T3"]),
        "inp_T4U": float(DEFAULT_PATIENT_VALUES["T4U"]),
        "inp_age": int(DEFAULT_PATIENT_VALUES["age"]),
        "inp_sex": "Nữ (F)" if DEFAULT_PATIENT_VALUES["sex"] == "F" else "Nam (M)",
        "inp_thyroid_surgery": bool(DEFAULT_PATIENT_VALUES["thyroid_surgery"]),
        "inp_on_thyroxine": bool(DEFAULT_PATIENT_VALUES["on_thyroxine"]),
        "inp_query_hypothyroid": bool(DEFAULT_PATIENT_VALUES["query_hypothyroid"]),
        "inp_sick": bool(DEFAULT_PATIENT_VALUES["sick"]),
        "inp_pregnant": bool(DEFAULT_PATIENT_VALUES["pregnant"]),
        "inp_lithium": bool(DEFAULT_PATIENT_VALUES["lithium"]),
        "inp_goitre": bool(DEFAULT_PATIENT_VALUES["goitre"]),
        "inp_hypopituitary": bool(DEFAULT_PATIENT_VALUES["hypopituitary"]),
        "analysis_response": None,
        "last_request": None,
        "analysis_id": "Chưa phân tích",
        "explanation_text": "",
        "needs_explanation_stream": False,
        "pending_explanation_stream": None,
        "chat_history": [],
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def _apply_preset_callback() -> None:
    """Nạp thông số ca bệnh mẫu vào st.session_state mà không kích hoạt phân tích API."""
    selected = st.session_state.get("preset_selector")
    case = SAMPLE_CASES.get(selected)
    if not case:
        return

    st.session_state["inp_TSH"] = float(case["TSH"])
    st.session_state["inp_TT4"] = float(case["TT4"])
    st.session_state["inp_FTI"] = float(case["FTI"])
    st.session_state["inp_T3"] = float(case["T3"])
    st.session_state["inp_T4U"] = float(case["T4U"])
    st.session_state["inp_age"] = int(case["age"])
    st.session_state["inp_sex"] = "Nữ (F)" if case["sex"] == "F" else "Nam (M)"
    st.session_state["inp_thyroid_surgery"] = bool(case["thyroid_surgery"])
    st.session_state["inp_on_thyroxine"] = bool(case["on_thyroxine"])
    st.session_state["inp_query_hypothyroid"] = bool(case["query_hypothyroid"])
    st.session_state["inp_sick"] = bool(case["sick"])
    st.session_state["inp_pregnant"] = bool(case["pregnant"])
    st.session_state["inp_lithium"] = bool(case["lithium"])
    st.session_state["inp_goitre"] = bool(case["goitre"])
    st.session_state["inp_hypopituitary"] = bool(case["hypopituitary"])


def _normalize_stream_output(raw: Any) -> str:
    """Chuẩn hóa kết quả trả về từ st.write_stream thành chuỗi."""
    if raw is None:
        return ""
    if isinstance(raw, list):
        return "".join(str(part) for part in raw)
    return str(raw)


def _render_intake_column(service: CDSSService) -> None:
    """Render cột trái: Chọn ca bệnh mẫu và form nhập thông số bệnh nhân."""
    st.markdown(
        render_section_header_html("Thông tin ca bệnh", "patient"),
        unsafe_allow_html=True,
    )

    st.selectbox(
        "Ca bệnh mẫu đối chiếu:",
        options=[PRESET_PLACEHOLDER, *SAMPLE_CASES.keys()],
        key="preset_selector",
        on_change=_apply_preset_callback,
    )

    with st.form("patient_form"):
        st.markdown(
            render_section_caption_html("Chỉ số xét nghiệm huyết thanh", "lab"),
            unsafe_allow_html=True,
        )

        r1c1, r1c2 = st.columns(2)
        with r1c1:
            tsh = st.number_input(
                "TSH (mU/L)",
                min_value=0.0,
                max_value=1000.0,
                step=0.01,
                format="%.2f",
                key="inp_TSH",
                help="Tham chiếu: 0.4 – 4.0 mU/L",
            )
            st.caption("Tham chiếu: 0.4 – 4.0 mU/L")
        with r1c2:
            tt4 = st.number_input(
                "TT4 (nmol/L)",
                min_value=0.0,
                max_value=1000.0,
                step=0.1,
                format="%.1f",
                key="inp_TT4",
                help="Tham chiếu: 60 – 150 nmol/L",
            )
            st.caption("Tham chiếu: 60 – 150 nmol/L")

        r2c1, r2c2 = st.columns(2)
        with r2c1:
            fti = st.number_input(
                "FTI (chỉ số)",
                min_value=0.0,
                max_value=1000.0,
                step=0.1,
                format="%.1f",
                key="inp_FTI",
                help="Tham chiếu: 65 – 150. Nhập 0 để tự tính từ TT4 / T4U.",
            )
            st.caption("Tham chiếu: 65 – 150 (0 = tự tính)")
        with r2c2:
            t3 = st.number_input(
                "T3 (nmol/L)",
                min_value=0.0,
                max_value=100.0,
                step=0.01,
                format="%.2f",
                key="inp_T3",
                help="Tham chiếu: 1.2 – 3.1 nmol/L",
            )
            st.caption("Tham chiếu: 1.2 – 3.1 nmol/L")

        t4u = st.number_input(
            "T4U (hệ số hấp thu)",
            min_value=0.0,
            max_value=10.0,
            step=0.01,
            format="%.2f",
            key="inp_T4U",
            help="Tham chiếu: 0.8 – 1.3",
        )
        st.caption("Tham chiếu: 0.8 – 1.3")

        st.markdown(
            render_section_caption_html("Thông tin nhân khẩu học", "user"),
            unsafe_allow_html=True,
        )
        d1, d2 = st.columns(2)
        with d1:
            age = st.number_input(
                "Tuổi",
                min_value=1,
                max_value=120,
                step=1,
                key="inp_age",
            )
        with d2:
            sex_label = st.selectbox(
                "Giới tính",
                options=["Nữ (F)", "Nam (M)"],
                key="inp_sex",
            )

        with st.expander("Tiền sử & Triệu chứng lâm sàng", expanded=True):
            c1, c2 = st.columns(2)
            with c1:
                thyroid_surgery = st.checkbox("Phẫu thuật giáp", key="inp_thyroid_surgery")
                query_hypothyroid = st.checkbox("Nghi suy giáp", key="inp_query_hypothyroid")
                pregnant = st.checkbox("Đang mang thai", key="inp_pregnant")
                goitre = st.checkbox("Bướu cổ", key="inp_goitre")
            with c2:
                on_thyroxine = st.checkbox("Đang dùng T4", key="inp_on_thyroxine")
                sick = st.checkbox("Bệnh cấp tính", key="inp_sick")
                lithium = st.checkbox("Dùng Lithium", key="inp_lithium")
                hypopituitary = st.checkbox("Suy tuyến yên", key="inp_hypopituitary")

        submitted = st.form_submit_button(
            "▶ Phân tích ca bệnh",
            type="primary",
            use_container_width=True,
        )

    if submitted:
        fti_val = None if (fti is None or float(fti) <= 0.0) else float(fti)
        req = PatientInputRequest(
            TSH=float(tsh) if tsh is not None else None,
            TT4=float(tt4) if tt4 is not None else None,
            FTI=fti_val,
            T3=float(t3) if t3 is not None else None,
            T4U=float(t4u) if t4u is not None else None,
            age=int(age) if age is not None else None,
            sex="F" if "F" in str(sex_label) else "M",
            thyroid_surgery=bool(thyroid_surgery),
            on_thyroxine=bool(on_thyroxine),
            query_hypothyroid=bool(query_hypothyroid),
            sick=bool(sick),
            pregnant=bool(pregnant),
            lithium=bool(lithium),
            goitre=bool(goitre),
            hypopituitary=bool(hypopituitary),
            explanation_mode="auto",
        )
        with st.spinner("Đang phân tích ca bệnh bằng C5.0, Machine Learning (TreeSHAP) và RAG..."):
            response, stream_gen = service.predict_and_explain_stream(req)

        st.session_state["analysis_response"] = response
        st.session_state["last_request"] = req
        st.session_state["analysis_id"] = f"ana-{uuid.uuid4().hex[:8]}"
        st.session_state["explanation_text"] = ""
        st.session_state["needs_explanation_stream"] = True
        st.session_state["pending_explanation_stream"] = stream_gen
        st.session_state["chat_history"] = []


def _render_explanation_tab(response: CDSSResponse) -> None:
    """Render Tab 2: Hiểu về kết quả (stream 1 lần và cache vào session_state)."""
    is_valid = bool(response.is_valid_validation)
    val_badge = (
        '<span class="v2-badge v2-badge-success">Đã xác thực</span>'
        if is_valid
        else '<span class="v2-badge v2-badge-danger">Cảnh báo hậu kiểm</span>'
    )
    st.markdown(
        render_section_header_html(
            "Hiểu về kết quả (Báo cáo diễn giải lâm sàng)",
            "doc",
            val_badge,
        ),
        unsafe_allow_html=True,
    )

    if st.session_state.get("needs_explanation_stream") and st.session_state.get("pending_explanation_stream") is not None:
        stream_gen = st.session_state["pending_explanation_stream"]
        st.session_state["pending_explanation_stream"] = None
        st.session_state["needs_explanation_stream"] = False
        raw_out = st.write_stream(stream_gen)
        full_text = _normalize_stream_output(raw_out).strip()
        if not full_text:
            full_text = response.explanation_markdown or ""
        st.session_state["explanation_text"] = full_text
    else:
        cached_text = st.session_state.get("explanation_text") or response.explanation_markdown
        if cached_text:
            st.markdown(cached_text)
        else:
            st.info("Chưa có báo cáo diễn giải cho ca bệnh này.")

    st.caption(
        "Lưu ý: Nội dung diễn giải được tổng hợp tự động phục vụ nghiên cứu và học tập lâm sàng, "
        "không thay thế chẩn đoán hoặc chỉ định điều trị của bác sĩ chuyên khoa."
    )


def _render_chat_section(service: CDSSService) -> None:
    """Render card độc lập: Cùng tìm hiểu thêm (Multi-turn Follow-up Chatbox)."""
    st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

    hdr_col, clear_col = st.columns([5.2, 1.3], vertical_alignment="center")
    with hdr_col:
        st.markdown(
            render_section_header_html("Cùng tìm hiểu thêm", "chat"),
            unsafe_allow_html=True,
        )
        st.caption("Trao đổi trực tiếp về các chỉ số, TreeSHAP và y văn của ca bệnh vừa phân tích.")
    with clear_col:
        if st.button("Xóa hội thoại", key="clear_chat_btn", use_container_width=True):
            st.session_state["chat_history"] = []

    st.markdown(
        '<div style="font-size:0.74rem;font-weight:700;color:#607D6E;text-transform:uppercase;letter-spacing:0.04em;margin-bottom:6px;">Gợi ý câu hỏi:</div>',
        unsafe_allow_html=True,
    )

    pending_question: str | None = None
    q_row1_c1, q_row1_c2 = st.columns(2)
    with q_row1_c1:
        if st.button(QUICK_QUESTIONS[0], key="quick_q_0", use_container_width=True):
            pending_question = QUICK_QUESTIONS[0]
    with q_row1_c2:
        if st.button(QUICK_QUESTIONS[1], key="quick_q_1", use_container_width=True):
            pending_question = QUICK_QUESTIONS[1]

    q_row2_c1, q_row2_c2 = st.columns(2)
    with q_row2_c1:
        if st.button(QUICK_QUESTIONS[2], key="quick_q_2", use_container_width=True):
            pending_question = QUICK_QUESTIONS[2]
    with q_row2_c2:
        if st.button(QUICK_QUESTIONS[3], key="quick_q_3", use_container_width=True):
            pending_question = QUICK_QUESTIONS[3]

    with st.form("chat_input_form", clear_on_submit=True):
        in_col, send_col = st.columns([5.2, 1.1], vertical_alignment="center")
        with in_col:
            user_input = st.text_input(
                "Câu hỏi trao đổi",
                placeholder="Nhập câu hỏi của bạn về ca bệnh này...",
                label_visibility="collapsed",
                key="chat_text_input",
            )
        with send_col:
            send_clicked = st.form_submit_button("Gửi", type="primary", use_container_width=True)

    if send_clicked and user_input and user_input.strip():
        pending_question = user_input.strip()

    history_before_question = list(st.session_state.get("chat_history", []))
    if pending_question:
        st.session_state["chat_history"].append({"role": "user", "content": pending_question})

    messages = st.session_state.get("chat_history", [])
    if not messages:
        st.markdown(
            '<div style="text-align:center;padding:18px;color:#607D6E;font-style:italic;font-size:0.86rem;">'
            "Hệ thống đã sẵn sàng. Bạn có thể đặt câu hỏi hoặc chọn các câu hỏi gợi ý bên trên."
            "</div>",
            unsafe_allow_html=True,
        )
    else:
        for msg in messages:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

    if pending_question and st.session_state.get("last_request") is not None:
        with st.chat_message("assistant"):
            _, chat_gen = service.chat_stream(
                request=st.session_state["last_request"],
                user_question=pending_question,
                chat_history=history_before_question,
                explanation_mode="auto",
            )
            reply_raw = st.write_stream(chat_gen)
            reply_text = _normalize_stream_output(reply_raw).strip()
            if not reply_text:
                reply_text = "Không nhận được phản hồi từ hệ thống. Vui lòng thử lại."
        st.session_state["chat_history"].append({"role": "assistant", "content": reply_text})


def _render_workspace_column(service: CDSSService) -> None:
    """Render cột phải: Không gian lâm sàng, 4 Tabs và hộp thoại hỏi đáp."""
    response: CDSSResponse | None = st.session_state.get("analysis_response")
    if response is None:
        st.markdown(render_empty_workspace_html(), unsafe_allow_html=True)
        return

    if response.safety_override:
        st.markdown(render_override_banner_html(response), unsafe_allow_html=True)

    tab_overview, tab_explanation, tab_model, tab_evidence = st.tabs(
        [
            "Kết quả phân tích",
            "Hiểu về kết quả",
            "Chi tiết mô hình & SHAP",
            "Y văn tham khảo",
        ]
    )

    with tab_overview:
        if not response.safety_override:
            st.markdown(
                render_standard_assessment_banner_html(response),
                unsafe_allow_html=True,
            )
        st.markdown(
            render_key_labs_html(response, st.session_state.get("analysis_id", "ana-ready")),
            unsafe_allow_html=True,
        )
        st.markdown(render_overview_brief_html(response), unsafe_allow_html=True)

    with tab_explanation:
        _render_explanation_tab(response)

    with tab_model:
        st.markdown(render_dual_engine_html(response), unsafe_allow_html=True)
        st.markdown(render_shap_bipolar_html(response), unsafe_allow_html=True)

    with tab_evidence:
        st.markdown(render_citations_html(response), unsafe_allow_html=True)

    _render_chat_section(service)


def main() -> None:
    """Điểm khởi chạy chính của ứng dụng Streamlit V2."""
    _init_session_state()
    st.markdown(get_custom_css(), unsafe_allow_html=True)

    service = get_cdss_service()
    sys_status = service.check_system_status()
    st.markdown(
        render_topbar_html(str(sys_status.get("overall_status", "READY"))),
        unsafe_allow_html=True,
    )

    col_left, col_right = st.columns([1.05, 1.95], gap="large")
    with col_left:
        _render_intake_column(service)
    with col_right:
        _render_workspace_column(service)


if __name__ == "__main__":
    main()
