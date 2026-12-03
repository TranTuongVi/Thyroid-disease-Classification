# Hướng dẫn Triển khai lên Streamlit Community Cloud (`DEPLOYMENT.md`)

Tài liệu này hướng dẫn từng bước đưa thư mục `Thyroid-CDSS-Deploy` lên **GitHub** và triển khai lên **Streamlit Community Cloud** (Free Tier).

> [!CAUTION]
> **Bảo mật khóa API & dữ liệu:** Tuyệt đối **không** tạo hoặc commit `.streamlit/secrets.toml` hay `.env` chứa khóa API thật lên GitHub. Hệ thống phục vụ mục đích nghiên cứu/học tập, không tải dữ liệu bệnh nhân thực tế lên dịch vụ bên ngoài khi chưa được phép.

---

## Bước 1: Đưa `Thyroid-CDSS-Deploy` lên GitHub

Bạn nên tạo một repository GitHub riêng chứa trực tiếp nội dung bên trong thư mục `Thyroid-CDSS-Deploy/` (tức là `app.py`, `requirements.txt`, `runtime.txt`, `.streamlit/` nằm ngay ở thư mục gốc của repository).

1. **Kiểm tra trước khi push:**
   - Đảm bảo không có file `.streamlit/secrets.toml` hoặc `.env` trong thư mục.
   - Đảm bảo đã giữ nguyên `.gitignore` (đã chặn `.streamlit/secrets.toml`, `.env`, `__pycache__/`, `*.log`, `thyroid_cdss_quota_usage.json`).
   - Kiểm tra các artifact bắt buộc đều có mặt:
     - `machine_learning/artifacts/th2_hist_gradient_boosting.joblib`
     - `rag/chroma_db/chroma.sqlite3` và thư mục `rag/documents/`

2. **Khởi tạo Git và đẩy mã nguồn lên GitHub:**
   ```bash
   cd Thyroid-CDSS-Deploy
   git init
   git add .
   git status   # Kiểm tra chắc chắn không có secrets.toml hay .env
   git commit -m "Initial deploy package for Thyroid-CDSS"
   git branch -M main
   git remote add origin https://github.com/<your-username>/<your-repo-name>.git
   git push -u origin main
   ```

---

## Bước 2: Cấu hình trên Streamlit Community Cloud

1. Truy cập [share.streamlit.io](https://share.streamlit.io/) và đăng nhập bằng tài khoản GitHub.
2. Nhấn **Create app** → chọn **Yep, I have an app** (Deploy a public/private app from GitHub).
3. Điền thông tin triển khai:
   - **Repository:** `<your-username>/<your-repo-name>`
   - **Branch:** `main`
   - **Main file path:** `app.py`
4. Nhấn **Advanced settings...**:
   - **Python version:** Chọn **`3.13`** (khớp với `runtime.txt`).
   - **Secrets:** Dán cấu hình từ `.streamlit/secrets.toml.example` và thay bằng API key của bạn:
     ```toml
     GEMINI_API_KEY = "AIza..."
     GROQ_API_KEY = ""
     CLOUD_PROVIDER = "gemini"
     CLOUD_MODEL_GEMINI = "gemini-3.1-flash-lite"
     LLM_MODE = "auto"
     ```
     *(Nếu muốn chạy hoàn toàn không dùng Cloud API, đặt `LLM_MODE = "template"` hoặc để trống API key — hệ thống sẽ dùng `TemplateExplainer`.)*
5. Nhấn **Deploy!** và chờ quá trình cài đặt gói + khởi động container hoàn tất.

---

## Bước 3: Lưu ý vận hành & Xử lý sự cố (Troubleshooting)

### 1. Giới hạn RAM trên Streamlit Community Cloud Free Tier (~1 GB)
- Gói thư viện bao gồm `torch` (CPU wheel), `sentence-transformers`, `chromadb`, `scikit-learn` và `shap`.
- `app.py` sử dụng `@st.cache_resource` cho hàm `get_cdss_service()` để mô hình ML, TreeSHAP, ChromaDB và embedding `all-MiniLM-L6-v2` chỉ được nạp **một lần duy nhất** trên tiến trình server, hạn chế lặp lại cấp phát RAM qua mỗi lượt tương tác.
- **Nếu gặp lỗi Out-of-Memory (OOM) khi khởi động hoặc chạy đồng thời nhiều phiên:**
  - Khởi động lại ứng dụng (**Manage app → Reboot app**).
  - Tránh chạy nhiều worker hoặc tăng kích thước batch không cần thiết.

### 2. Lần khởi chạy đầu tiên tải mô hình Embedding (`all-MiniLM-L6-v2`)
- `rag/config.py` đặt `local_files_only = True` theo mặc định, nhưng `EmbeddingManager.load_model()` (`rag/embedding_manager.py`) tự động fallback sang `local_files_only = False` nếu chưa có cache cục bộ trên container Linux.
- Ở lần truy xuất RAG đầu tiên trên container mới, hệ thống sẽ tải mô hình `all-MiniLM-L6-v2` (~90 MB) từ HuggingFace Hub, có thể mất thêm 30–90 giây tùy tốc độ mạng container.
- Nếu `rag/chroma_db/` bị thiếu hoặc rỗng, `KnowledgeBase.ensure_ready()` tự động tái lập 183 chunks từ `rag/documents/project_docs/` và `rag/documents/fact_sheets/`.

### 3. Xử lý lỗi PyTorch CPU wheel trong `requirements.txt`
- `requirements.txt` sử dụng `--extra-index-url https://download.pytorch.org/whl/cpu` với `torch==2.15.0+cpu` để giảm dung lượng tải thay vì bản CUDA.
- Nếu môi trường triển khai (hoặc phiên bản Python/OS khác) báo không tìm thấy wheel `torch==2.15.0+cpu`, hãy kiểm tra lại Python version đã chọn đúng **`3.13`** trong **Advanced settings** hay chưa, hoặc kiểm tra nhật ký build trên bảng điều khiển Streamlit Cloud.

### 4. Giới hạn Gemini API Free Tier (HTTP 429 / Quota)
- `GeminiClient` và `GroqClient` không thực hiện retry dồn dập khi gặp `HTTP 429` (`RateLimitError`) hoặc timeout.
- Khi gặp HTTP 429, timeout hoặc hết ngân sách token ngày trong `QuotaManager` (mặc định `150,000` tokens/ngày, lưu tại thư mục tạm của hệ điều hành), `ThyroidExplainer` tự động chuyển sang `TemplateExplainer` (0 token) kèm thông báo `Safe Fallback`, đảm bảo ứng dụng không bị treo hoặc crash.
