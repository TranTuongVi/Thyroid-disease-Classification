# Báo cáo Kiểm định Đóng gói Triển khai (`DEPLOYMENT_AUDIT.md`)

Tài liệu này ghi nhận toàn bộ kết quả kiểm định chất lượng (Deployment QA), kiểm tra tính tương đương (Parity), bảo mật, tính tương thích Linux/Cloud và kiểm toán dung lượng cho gói triển khai **`Thyroid-CDSS-Deploy`**.

---

## 1. Phạm vi tệp đã sao chép, tạo mới và loại trừ

### 1.1. Tệp giữ nguyên từ kho nguồn gốc (`SAME`)
- **Backend & Schemas:** `backend/__init__.py`
- **Rule-based Engine:** `rule_based/c5_original_rules.json`, `rule_based/data_adapter.py`, `rule_based/feature_mapping.json`, `rule_based/rule_engine.py`
- **Machine Learning & Artifacts:** `machine_learning/__init__.py`, `machine_learning/config.py`, `machine_learning/inference.py`, `machine_learning/preprocessing.py`, `machine_learning/artifacts/model_metadata.json`, `machine_learning/artifacts/th2_hist_gradient_boosting.joblib`
- **Explainable AI (TreeSHAP):** `xai/__init__.py`, `xai/explainer.py`, `xai/schemas.py`
- **RAG & Kho tri thức (183 chunks):** `rag/__init__.py`, `rag/bm25_index.py`, `rag/config.py`, `rag/document_processor.py`, `rag/query_router.py`, `rag/retriever.py`, `rag/text_chunker.py`, `rag/vector_store.py`, `rag/chroma_db/*`, `rag/documents/fact_sheets/*` (8 tệp), `rag/documents/project_docs/*` (6 tệp)
- **LLM Core:** `llm/cloud_client.py`, `llm/context_builder.py`, `llm/context_compressor.py`, `llm/prompt_templates.py`, `llm/response_cache.py`, `llm/response_validator.py`, `llm/schemas.py`, `llm/template_explainer.py`

### 1.2. Tệp tạo mới phục vụ triển khai (`NEW_IN_DEPLOY`)
- `.streamlit/config.toml` — Cấu hình giao diện sáng (light theme), `headless = true`, tắt thống kê sử dụng.
- `.streamlit/secrets.toml.example` — Mẫu cấu hình khóa API và chế độ LLM cho Streamlit Secrets.
- `app.py`, `ui_helpers.py` — Giao diện Streamlit V2 độc lập gọi trực tiếp `backend.service.CDSSService`.
- `requirements.txt`, `runtime.txt` — Khai báo 15 gói phụ thuộc (kèm `--extra-index-url https://download.pytorch.org/whl/cpu`) và phiên bản `python-3.13`.
- `rule_based/__init__.py` — Khởi tạo package cho `rule_based/`.
- `README.md`, `DEPLOYMENT.md`, `DEPLOYMENT_AUDIT.md` — Tài liệu hướng dẫn chạy cục bộ, triển khai Streamlit Cloud và báo cáo kiểm định.

### 1.3. Tệp chỉnh sửa cho Cloud / Linux (`MODIFIED`)
- `.gitignore` — Bổ sung quy tắc chặn `.streamlit/secrets.toml`, `.env`, `.env.*`, `__pycache__/`, `.pytest_cache/`, `.venv/`, `*.log`, `thyroid_cdss_quota_usage.json`.
- `backend/schemas.py`, `backend/service.py` — Bổ sung các trường TreeSHAP (`ml_top_features`, `ml_expected_value`, `ml_is_additive`, v.v.) và bằng chứng RAG trực tiếp trên `CDSSResponse`, hỗ trợ tham số `provider` cho `PatientInputRequest`.
- `llm/__init__.py`, `llm/config.py`, `llm/explainer.py`, `llm/quota_manager.py` — Loại bỏ hoàn toàn `llm.ollama_client`; bổ sung `_read_secret_or_env()` ưu tiên `st.secrets` khi chạy trong Streamlit runtime; lưu file theo dõi quota vào `tempfile.gettempdir()`; hỗ trợ `GeminiClient`, `GroqClient`, `MockCloudClient` và fallback tức thì sang `TemplateExplainer`.
- `rag/embedding_manager.py`, `rag/knowledge_base.py` — Tự động fallback `local_files_only=False` nếu chưa có cache HuggingFace cục bộ; `ensure_ready()` tự tái lập chỉ mục từ `rag/documents/project_docs/` (`prepare_if_missing=False`) và `rag/documents/fact_sheets/` nếu `chroma_db` rỗng.

### 1.4. Thành phần loại trừ từ kho gốc và lý do
- `data/` (`allhypo.data`, `allhypo.test`, `allhypo.names` gốc): Không cần thiết khi suy luận; bản sao `allhypo.names` phục vụ RAG đã nằm trong `rag/documents/project_docs/allhypo.names`.
- `machine_learning/artifacts/th1_hist_gradient_boosting.joblib`, `th1_random_forest.joblib`, `th2_random_forest.joblib`: Ứng dụng sản phẩm chỉ dùng `TH2:hist_gradient_boosting`, loại bỏ các artifact không sử dụng để giảm dung lượng.
- `llm/ollama_client.py`: Loại bỏ để tách hẳn phụ thuộc Ollama cục bộ khỏi gói Cloud.
- `backend_api/`, `frontend_v2/`: Kiến trúc FastAPI + SPA riêng của bản cục bộ không dùng trên Streamlit Cloud.
- `notebooks/`, `tests/`, `report/`, `references/`, `_archive/`, `.venv/`, `.pytest_cache/`, `.env`, các file `XAI_*`, `*.docx`, `*.xlsx`, `*.bat`, `AGENTS.md`: Dữ liệu nghiên cứu, kiểm thử phát triển, bí mật cục bộ và file trung gian không thuộc runtime triển khai.

---

## 2. Ma trận Kiểm định (Verification Matrix)

Mọi bài kiểm tra dưới đây được thực thi trong môi trường cô lập với `cwd = Thyroid-CDSS-Deploy` và đã xác minh `sys.path` **không** chứa thư mục gốc `Thyroid-CDSS`.

| Hạng mục | Nội dung kiểm tra | Trạng thái | Bằng chứng ghi nhận |
| :--- | :--- | :---: | :--- |
| **1A. Module Imports & No-Ollama** | Import 10 module chính (`app`, `ui_helpers`, `backend.service`, `machine_learning.inference`, `xai.explainer`, `rule_based.rule_engine`, `rag.knowledge_base`, `llm.explainer`, `llm.cloud_client`, `llm.config`); xác minh `llm.ollama_client` không tồn tại. | **PASS** | Toàn bộ 10 module nạp từ `Thyroid-CDSS-Deploy`; `importlib.import_module("llm.ollama_client")` ném `ModuleNotFoundError`. |
| **1B. Parity Test (Original vs Deploy)** | So sánh 2 tiến trình Python tách biệt trên 10 ca bệnh đa dạng (4 ca chuẩn, thiếu FTI tự tính, thiếu xét nghiệm bộ phận, `on_thyroxine`, `thyroid_surgery`, `pregnant`, ca xung đột). | **PASS** | Khớp 10/10 ca trên toàn bộ trường: `predicted_class`, `triggered_rule_ids`, `clinical_alert`, `safety_override`, `ml_predicted_class`, `ml_probabilities` (sai số $\le 10^{-6}$), `consistency_status`, `ml_top_features` (`signed_shap`), `expected_value` và `is_additive`. |
| **1C. RAG Retrieval & Cold-Rebuild** | Kiểm tra `chroma_db` (183 chunks), truy vấn Hybrid Search trả về trích dẫn có DOI thật, và thử nghiệm `ensure_ready()` trên thư mục tạm rỗng. | **PASS** | `chroma_db` đạt `183` chunks; truy vấn trả về 5 kết quả với DOI (`10.1089/105072503321086962`, `10.4158/EP12280.GL`, `10.24432/C5D010`); cold-rebuild vào thư mục tạm tạo đủ `183` chunks và truy xuất thành công 3 kết quả. |
| **1D. Cloud LLM Mock & Fallback** | Mock `GeminiClient` hợp lệ qua `ResponseValidator` (5 tiêu chí kiểm tra); mô phỏng HTTP 429 (`RateLimitError`), timeout (`CloudAPIError`), thiếu API key, `chat_stream()`, và `LLMConfig.from_env()` qua env var + mocked `st.secrets`. | **PASS** | Phản hồi mock hợp lệ đạt `cloud:gemini` và `is_valid=True` (5 chi tiết kiểm định); HTTP 429 và timeout fallback ngay về `template_fallback` với đúng 1 lần gọi (không retry storm); thiếu key fallback về `template_fallback`; `chat_stream()` stream & fallback an toàn; `st.secrets` được ưu tiên đúng. |
| **1E. Streamlit Headless Startup** | Khởi chạy `streamlit run app.py --server.headless true --server.port 8599` và kiểm tra `/_stcore/health`. | **PASS** | Endpoint `http://127.0.0.1:8599/_stcore/health` trả về HTTP `200` (`'ok'`), sau đó dừng tiến trình sạch. |
| **1F. Security, Path & Linux Case-Sensitivity** | Quét khóa API rò rỉ (`AIza`, `gsk_`, `sk-`), đường dẫn Windows (`D:\`, `C:\`, `Users\`), kiểm tra `.gitignore`, xác minh không tồn tại `.env`/`secrets.toml` và không xung đột hoa/thường trên Linux. | **PASS** | Không phát hiện khóa API hay đường dẫn máy cục bộ; không có `.env` hay `secrets.toml`; 0 xung đột tên tệp không phân biệt hoa/thường. *(Ghi chú: chuỗi `"ollama"` chỉ xuất hiện trong docstring lịch sử của `llm/prompt_templates.py` và comment ở `llm/schemas.py`, không có mã import/gọi Ollama).* |
| **1G. Cleanup & Size Audit** | Xóa toàn bộ `__pycache__` / `.pytest_cache` trong `Thyroid-CDSS-Deploy` và thống kê kích thước gói triển khai. | **PASS** | Đã dọn sạch cache và đo dung lượng chính xác ở Mục 3 bên dưới. |
| **Cloud Build & Live Network Tests** | Chạy `pip install -r requirements.txt` thực tế trên container Linux của Streamlit Community Cloud; tải `all-MiniLM-L6-v2` trong container trống không có cache; gọi mạng thật tới Gemini/Groq API; kiểm thử E2E bấm nút trên trình duyệt. | **NOT TESTED** | Không thể kiểm chứng thực tế trên máy Windows cục bộ nếu không deploy lên Streamlit Cloud hoặc thực hiện kết nối trả phí/mạng thật. |

*(Lưu ý: Không có bài kiểm tra nào trong phạm vi thực thi bị `FAIL` ở lần chạy xác nhận cuối cùng.)*

---

## 3. Kiểm toán Dung lượng & Tài nguyên Free Tier

### 3.1. Tổng quan dung lượng gói mã nguồn (`Thyroid-CDSS-Deploy`)
- **Tổng số tệp hoàn chỉnh:** `76` tệp (`73` tệp mã nguồn/artifact/tài liệu RAG cốt lõi + `3` tệp tài liệu triển khai `README.md`, `DEPLOYMENT.md`, `DEPLOYMENT_AUDIT.md`), không còn thư mục `__pycache__` hoặc `.pytest_cache`.
- **Dung lượng cốt lõi (73 tệp):** `4,281,077` bytes (`4.083 MB`).
- **Tổng dung lượng trọn gói (76 tệp):** `~4.105 MB` (`4.10 MB`).
- **Top các tệp lớn nhất:**
  1. `rag/chroma_db/chroma.sqlite3`: `2,363,392` bytes (`2,308.00 KB`)
  2. `machine_learning/artifacts/th2_hist_gradient_boosting.joblib`: `997,884` bytes (`974.50 KB`)
  3. 3 tệp `rag/chroma_db/<uuid>/data_level0.bin`: mỗi tệp `167,600` bytes (`163.67 KB`)
  4. `ui_helpers.py`: `45,567` bytes (`44.50 KB`)

### 3.2. Tài nguyên khi chạy trên Streamlit Community Cloud Free Tier
- **Kích thước gói đẩy lên Git:** ~`4.1 MB` — rất nhẹ so với giới hạn repository GitHub và băng thông clone.
- **Lưu ý cài đặt & bộ nhớ RAM (~1 GB giới hạn Free Tier):**
  - Dù thư mục repo chỉ ~`4.1 MB`, khi cài đặt `requirements.txt` trên container sẽ tải thêm các gói Python nặng như `torch` (CPU), `sentence-transformers`, `chromadb`, `scikit-learn`, `shap`, đồng thời lần chạy đầu tải model `all-MiniLM-L6-v2` (~90 MB) từ HuggingFace Hub.
  - `app.py` dùng `@st.cache_resource` cho `CDSSService` nhằm tránh nạp lại mô hình qua các lần rerun.
- **Hạn chế còn tồn tại:**
  1. `rag/document_processor.py` vẫn giữ hằng số `PROJECT_DOC_RELATIVE_PATHS` trỏ tới cấu trúc kho gốc (`rule_based/README.md`, `data/allhypo.names`, `references/SOURCES.md`, `rule_based/orchestration/decision_brief.md`), chỉ dùng nếu gọi `prepare_project_docs()`. Trong runtime bình thường, `KnowledgeBase.ensure_ready()` đặt `prepare_if_missing=False` và đọc trực tiếp 6 tệp đã đóng gói sẵn trong `rag/documents/project_docs/`, nên không gây lỗi.
  2. `machine_learning/config.py` định nghĩa `TRAIN_DATA_PATH` và `TEST_DATA_PATH` trỏ tới `data/allhypo.data` và `data/allhypo.test` (vốn đã loại trừ), nhưng hàm suy luận `ThyroidMLPredictor` (`machine_learning/inference.py`) chỉ dùng `ARTIFACTS_DIR`, không đọc tập huấn luyện/kiểm thử.
  3. Các bài kiểm tra LLM trong kiểm định này dùng mock `GeminiClient` và mô phỏng lỗi; hành vi gọi API thật với key người dùng trên mạng công cộng cần được kiểm chứng lại sau khi deploy thực tế.
