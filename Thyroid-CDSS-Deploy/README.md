# Thyroid-CDSS — Hệ thống Hỗ trợ Quyết định Lâm sàng Phân loại Suy giáp

**Thyroid-CDSS** là ứng dụng Web hỗ trợ quyết định lâm sàng phục vụ mục đích **nghiên cứu và học tập** trong bài toán phân loại suy giáp trên bộ dữ liệu **UCI Allhypo** (`negative`, `compensated hypothyroid`, `primary hypothyroid`), kết hợp cơ chế cảnh báo an toàn cho ca bệnh nghi ngờ **suy giáp thứ phát / trung ương** (`secondary hypothyroid` — nằm ngoài phạm vi phân loại của mô hình 3 lớp).

> [!WARNING]
> **Tuyên bố miễn trừ trách nhiệm y tế:** Hệ thống chỉ phục vụ mục đích nghiên cứu khoa học và học tập, **chưa được xác nhận để sử dụng trong chẩn đoán hoặc điều trị lâm sàng thực tế**. Mọi kết quả phân tích chỉ mang tính tham khảo và không thay thế quyết định chuyên môn của bác sĩ.

---

## 1. Kiến trúc hệ thống

Phiên bản `Thyroid-CDSS-Deploy` đóng gói đầy đủ 5 tầng suy luận trong một ứng dụng Streamlit độc lập, tối ưu cho triển khai cục bộ hoặc trên **Streamlit Community Cloud**:

```mermaid
flowchart TD
    UI["Streamlit UI (app.py + ui_helpers.py)"] --> Service["CDSSService (backend/service.py)"]
    Service --> Rule["Rule Engine C5.0 (9 quy tắc + Safety Override)"]
    Service --> ML["ML Predictor (TH2 HistGradientBoosting)"]
    ML --> XAI["TreeSHAP Explainer (xai/explainer.py)"]
    Service --> RAG["RAG Hybrid Search (ChromaDB + BM25 + all-MiniLM-L6-v2)"]
    Rule --> LLM["ThyroidExplainer (llm/explainer.py)"]
    XAI --> LLM
    RAG --> LLM
    LLM --> Cloud["Cloud LLM Free Tier (Gemini / Groq)"]
    LLM --> Fallback["TemplateExplainer (0-token Deterministic Fallback)"]
    Cloud --> Validator["ResponseValidator (Hậu kiểm nhãn, DOI, disclaimer)"]
    Fallback --> Validator
```

### Danh sách module chính

| Thành phần | Đường dẫn | Chức năng |
| :--- | :--- | :--- |
| **Giao diện Streamlit** | `app.py`, `ui_helpers.py` | Nhập thông số xét nghiệm (`TSH`, `TT4`, `FTI`, `T3`, `T4U`), ca bệnh mẫu, biểu đồ TreeSHAP, trích dẫn RAG và hội thoại tiếp nối. |
| **Tầng điều phối** | `backend/` (`service.py`, `schemas.py`) | Điều phối Rule Engine, ML + TreeSHAP, RAG và LLM; tự động tính `FTI = TT4 / T4U` nếu thiếu; đối chiếu `AGREEMENT` / `DISAGREEMENT` và kích hoạt `Clinical Safety Override`. |
| **Hệ quy tắc C5.0** | `rule_based/` (`rule_engine.py`, `data_adapter.py`, `c5_original_rules.json`) | Thực thi 9 quy tắc C5.0 nguyên bản và phát hiện dấu hiệu nghi ngờ suy giáp trung ương (`SUSPECT_SECONDARY_HYPOTHYROID`). |
| **Machine Learning** | `machine_learning/` (`inference.py`, `preprocessing.py`, `artifacts/th2_hist_gradient_boosting.joblib`) | Dự đoán xác suất 3 lớp bằng pipeline `StatelessCleaner` + `KNNMissingImputer` + `HistGradientBoostingClassifier` (tập đặc trưng `TH2`). |
| **Explainable AI** | `xai/` (`explainer.py`, `schemas.py`) | Tính toán giá trị đóng góp cục bộ `TreeSHAP` (`tree_path_dependent`, `raw` log-odds) và kiểm tra tính cộng tính (`additivity_residual`). |
| **RAG Hybrid Search** | `rag/` (`knowledge_base.py`, `retriever.py`, `vector_store.py`, `bm25_index.py`, `chroma_db/`, `documents/`) | Truy xuất bằng chứng từ 183 chunks (`project_docs/` và `fact_sheets/`) kết hợp ChromaDB (`all-MiniLM-L6-v2`) và BM25. |
| **Diễn giải LLM** | `llm/` (`explainer.py`, `cloud_client.py`, `config.py`, `template_explainer.py`, `response_validator.py`, `quota_manager.py`) | Gọi Cloud LLM (`Gemini` / `Groq`) qua `st.secrets` hoặc biến môi trường; tự động fallback về `TemplateExplainer` (0 token) khi thiếu key, vượt quota hoặc gặp HTTP 429 / timeout. |

---

## 2. Hướng dẫn chạy cục bộ (Local Run Guide)

### Yêu cầu môi trường
- Python **3.13** (xem `runtime.txt`).
- Đã cài đặt các thư viện trong `requirements.txt`.

### Các bước thực hiện

1. **Tạo và kích hoạt môi trường ảo (khuyến nghị):**
   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .venv\Scripts\Activate.ps1
   # Linux / macOS:
   source .venv/bin/activate
   ```

2. **Cài đặt thư viện phụ thuộc:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Cấu hình khóa API (tùy chọn — bỏ qua bước này nếu chỉ chạy chế độ Template 0-token):**
   Sao chép file mẫu `.streamlit/secrets.toml.example` thành `.streamlit/secrets.toml`:
   ```bash
   # Windows PowerShell:
   Copy-Item .streamlit\secrets.toml.example .streamlit\secrets.toml
   # Linux / macOS:
   cp .streamlit/secrets.toml.example .streamlit/secrets.toml
   ```
   Sau đó mở `.streamlit/secrets.toml` và điền `GEMINI_API_KEY` (hoặc `GROQ_API_KEY` nếu chọn `CLOUD_PROVIDER = "groq"`). Không commit file `.streamlit/secrets.toml` lên Git (đã được chặn trong `.gitignore`).

4. **Khởi chạy ứng dụng Streamlit:**
   ```bash
   streamlit run app.py
   ```
   Trình duyệt sẽ mở giao diện tại `http://localhost:8501`.

> [!NOTE]
> Nếu không cấu hình API key hoặc khi API gặp giới hạn tần suất (HTTP 429), hệ thống tự động chuyển sang `TemplateExplainer` tất định (0 token) và vẫn cung cấp đầy đủ kết quả C5.0, ML + TreeSHAP, đối chiếu nhất quán và trích dẫn RAG.
