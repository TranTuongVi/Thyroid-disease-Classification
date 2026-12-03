"""Các hàm trợ giúp giao diện Streamlit V2 cho Thyroid-CDSS-Deploy."""

from __future__ import annotations

import html
from typing import Any

from backend.schemas import CDSSResponse

# ==============================================================================
# CA BỆNH MẪU ĐỐI CHIẾU & GIÁ TRỊ MẶC ĐỊNH (ĐỒNG BỘ VỚI FRONTEND V2)
# ==============================================================================

PRESET_PLACEHOLDER = "-- Chọn ca bệnh mẫu --"

SAMPLE_CASES: dict[str, dict[str, Any]] = {
    "Ca 1: Suy giáp nguyên phát (Primary)": {
        "age": 65,
        "sex": "F",
        "TSH": 28.5,
        "TT4": 35.0,
        "FTI": 30.4,
        "T3": 0.8,
        "T4U": 1.15,
        "thyroid_surgery": False,
        "on_thyroxine": False,
        "query_hypothyroid": True,
        "sick": False,
        "pregnant": False,
        "lithium": False,
        "goitre": False,
        "hypopituitary": False,
    },
    "Ca 2: Suy giáp bù (Compensated)": {
        "age": 42,
        "sex": "F",
        "TSH": 9.8,
        "TT4": 92.0,
        "FTI": 90.2,
        "T3": 1.8,
        "T4U": 1.02,
        "thyroid_surgery": False,
        "on_thyroxine": False,
        "query_hypothyroid": False,
        "sick": False,
        "pregnant": False,
        "lithium": False,
        "goitre": False,
        "hypopituitary": False,
    },
    "Ca 3: Bình giáp (Negative)": {
        "age": 30,
        "sex": "M",
        "TSH": 1.8,
        "TT4": 115.0,
        "FTI": 117.3,
        "T3": 2.1,
        "T4U": 0.98,
        "thyroid_surgery": False,
        "on_thyroxine": False,
        "query_hypothyroid": False,
        "sick": False,
        "pregnant": False,
        "lithium": False,
        "goitre": False,
        "hypopituitary": False,
    },
    "Ca 4: Nghi ngờ suy giáp trung ương (DEC-004)": {
        "age": 35,
        "sex": "F",
        "TSH": 2.1,
        "TT4": 42.0,
        "FTI": 47.7,
        "T3": 0.7,
        "T4U": 0.88,
        "thyroid_surgery": False,
        "on_thyroxine": False,
        "query_hypothyroid": True,
        "sick": False,
        "pregnant": False,
        "lithium": False,
        "goitre": False,
        "hypopituitary": True,
    },
}

DEFAULT_PATIENT_VALUES: dict[str, Any] = {
    "age": 60,
    "sex": "F",
    "TSH": 85.0,
    "TT4": 25.0,
    "FTI": 26.3,
    "T3": 0.7,
    "T4U": 0.95,
    "thyroid_surgery": False,
    "on_thyroxine": False,
    "query_hypothyroid": True,
    "sick": False,
    "pregnant": False,
    "lithium": False,
    "goitre": False,
    "hypopituitary": False,
}

QUICK_QUESTIONS: tuple[str, ...] = (
    "Vì sao các chỉ số này bất thường?",
    "Cần xét nghiệm thêm gì?",
    "Hướng điều trị thường gặp là gì?",
    "Nguồn y văn nào hỗ trợ kết quả?",
)

SVG_ICONS: dict[str, str] = {
    "brand": '<svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-1 14.5v-9l6 4.5-6 4.5z"/></svg>',
    "wifi": '<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><path d="M12 3C7.03 3 2.62 5.06.01 8.41L12 23 23.99 8.41C21.38 5.06 16.97 3 12 3zm0 3.5c3.55 0 6.78 1.45 9.15 3.8L12 21.3 2.85 10.3C5.22 7.95 8.45 6.5 12 6.5z"/></svg>',
    "alert": '<svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M1 21h22L12 2 1 21zm12-3h-2v-2h2v2zm0-4h-2v-4h2v4z"/></svg>',
    "patient": '<svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><path d="M19 3h-4.18C14.4 1.84 13.3 1 12 1s-2.4.84-2.82 2H5c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h14c1.1 0 2-.9 2-2V5c0-1.1-.9-2-2-2zm-7 0c.55 0 1 .45 1 1s-.45 1-1 1-1-.45-1-1 .45-1 1-1zm0 4c1.66 0 3 1.34 3 3s-1.34 3-3 3-3-1.34-3-3 1.34-3 3-3zm6 12H6v-1.4c0-2 4-3.1 6-3.1s6 1.1 6 3.1V19z"/></svg>',
    "lab": '<svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M9 2v2h1v7.17l-3.5 5.83C5.9 18.04 6.64 20 8.21 20h7.58c1.57 0 2.31-1.96 1.71-3l-3.5-5.83V4h1V2H9zm2 10.5V4h2v8.5l3 5H8l3-5z"/></svg>',
    "user": '<svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M12 12c2.21 0 4-1.79 4-4s-1.79-4-4-4-4 1.79-4 4 1.79 4 4 4zm0 2c-2.67 0-8 1.34-8 4v2h16v-2c0-2.66-5.33-4-8-4z"/></svg>',
    "shield": '<svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M12 1L3 5v6c0 5.55 3.84 10.74 9 12 5.16-1.26 9-6.45 9-12V5l-9-4zm-1 6h2v6h-2V7zm1 10.25c-.69 0-1.25-.56-1.25-1.25s.56-1.25 1.25-1.25 1.25.56 1.25 1.25-.56 1.25-1.25 1.25z"/></svg>',
    "info": '<svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm1 15h-2v-2h2v2zm0-4h-2V7h2v6z"/></svg>',
    "check": '<svg width="17" height="17" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-2 15l-5-5 1.41-1.41L10 14.17l7.59-7.59L19 8l-9 9z"/></svg>',
    "doc": '<svg width="17" height="17" viewBox="0 0 24 24" fill="currentColor"><path d="M14 2H6c-1.1 0-1.99.9-1.99 2L4 20c0 1.1.89 2 1.99 2H18c1.1 0 2-.9 2-2V8l-6-6zm2 16H8v-2h8v2zm0-4H8v-2h8v2zm-3-5V3.5L18.5 9H13z"/></svg>',
    "chart": '<svg width="17" height="17" viewBox="0 0 24 24" fill="currentColor"><path d="M5 9.2h3V19H5zM10.6 5h2.8v14h-2.8zm5.6 8H19v6h-2.8z"/><path d="M4 19h16v2H4z"/></svg>',
    "compare": '<svg width="17" height="17" viewBox="0 0 24 24" fill="currentColor"><path d="M19 3H5c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h14c1.1 0 2-.9 2-2V5c0-1.1-.9-2-2-2zm-5 14H7v-2h7v2zm3-4H7v-2h10v2zm0-4H7V7h10v2z"/></svg>',
    "book": '<svg width="17" height="17" viewBox="0 0 24 24" fill="currentColor"><path d="M18 2H6c-1.1 0-2 .9-2 2v16c0 1.1.9 2 2 2h12c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2zM6 4h5v8l-2.5-1.5L6 12V4z"/></svg>',
    "chat": '<svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><path d="M20 2H4c-1.1 0-1.99.9-1.99 2L2 22l4-4h14c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2zM6 9h12v2H6V9zm8 5H6v-2h8v2zm4-6H6V6h12v2z"/></svg>',
}


def clean_html(markup: str) -> str:
    """Loại bỏ thụt đầu dòng để tránh CommonMark diễn giải HTML thành code block."""
    return "\n".join(line.lstrip() for line in markup.splitlines()).strip()


def format_lab_value(val: Any) -> str:
    """Định dạng giá trị xét nghiệm an toàn cho hiển thị."""
    if val is None or val == "":
        return "—"
    try:
        num = float(val)
        if num.is_integer():
            return f"{num:.1f}"
        return f"{num:.2f}".rstrip("0").rstrip(".")
    except (TypeError, ValueError):
        return html.escape(str(val))


def get_custom_css() -> str:
    """Trả về CSS hệ thống thiết kế Sage Green Clinical (đồng bộ V2)."""
    return clean_html(
        """
        <style>
        :root {
          --bg-base: #F0F5F1;
          --soft-mint: #DCECE2;
          --sage-green: #A8C9B6;
          --sage-border: rgba(168, 201, 182, 0.50);
          --primary: #286653;
          --primary-hover: #1E4E3F;
          --foreground: #18352D;
          --text-muted: #4A635A;
          --text-dim: #607D6E;
          --glass-bg: rgba(255, 255, 255, 0.88);
          --glass-border: rgba(255, 255, 255, 0.90);
          --glass-shadow: 0 8px 30px rgba(31, 61, 45, 0.05), 0 1px 3px rgba(31, 61, 45, 0.03);
          --override-bg: rgba(255, 247, 237, 0.95);
          --override-border: #F97316;
          --override-title: #C2410C;
          --override-text: #7C2D12;
        }

        /* Ẩn các thành phần thừa của Streamlit mặc định */
        #MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stStatusWidget"] {
          display: none !important;
          visibility: hidden !important;
        }
        header[data-testid="stHeader"] {
          background: transparent !important;
          height: 0.5rem !important;
        }

        /* Nền y khoa tinh tế (Cross-grid + ECG motif + Sage radial gradient) */
        .stApp {
          background:
            radial-gradient(ellipse at 85% 10%, rgba(168, 201, 182, 0.45), transparent 45%),
            radial-gradient(ellipse at 10% 90%, rgba(220, 236, 226, 0.78), transparent 50%),
            var(--bg-base) !important;
          color: var(--foreground);
          font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
        }
        .stApp::before {
          content: "";
          position: fixed;
          inset: 0;
          z-index: 0;
          pointer-events: none;
          background-image: url("data:image/svg+xml,%3Csvg width='120' height='120' viewBox='0 0 120 120' xmlns='http://www.w3.org/2000/svg'%3E%3Cpath d='M0 60h45l4-15 6 30 5-22 4 7h56' fill='none' stroke='%23286653' stroke-width='1.2' stroke-opacity='0.038' stroke-linecap='round' stroke-linejoin='round'/%3E%3Cpath d='M90 20v14m-7-7h14' stroke='%23286653' stroke-width='1.5' stroke-opacity='0.035' stroke-linecap='round'/%3E%3Cpath d='M30 80v14m-7-7h14' stroke='%23286653' stroke-width='1.5' stroke-opacity='0.035' stroke-linecap='round'/%3E%3C/svg%3E");
          background-repeat: repeat;
          background-size: 120px 120px;
        }

        .block-container {
          position: relative;
          z-index: 1;
          padding-top: 1.0rem !important;
          padding-bottom: 2.5rem !important;
          max-width: 1480px !important;
        }

        /* Topbar Header */
        .v2-topbar {
          display: flex;
          justify-content: space-between;
          align-items: center;
          flex-wrap: wrap;
          gap: 12px;
          padding: 14px 24px;
          background: rgba(255, 255, 255, 0.88);
          backdrop-filter: blur(20px);
          border: 1px solid var(--glass-border);
          border-radius: 18px 18px 0 0;
          box-shadow: 0 2px 16px rgba(31, 61, 45, 0.04);
        }
        .v2-topbar-left {
          display: flex;
          align-items: center;
          gap: 14px;
        }
        .v2-brand-icon {
          width: 40px;
          height: 40px;
          background: linear-gradient(135deg, #286653, #1B4538);
          border-radius: 11px;
          display: flex;
          align-items: center;
          justify-content: center;
          color: #fff;
          box-shadow: 0 4px 12px rgba(40, 102, 83, 0.22);
          flex-shrink: 0;
        }
        .v2-brand-title {
          margin: 0;
          font-size: 1.2rem;
          font-weight: 750;
          color: var(--foreground);
          display: flex;
          align-items: center;
          gap: 9px;
          flex-wrap: wrap;
        }
        .v2-version-pill {
          font-size: 0.72rem;
          font-weight: 600;
          background: var(--soft-mint);
          color: var(--primary);
          padding: 2px 9px;
          border-radius: 9999px;
        }
        .v2-subtitle {
          margin: 2px 0 0;
          font-size: 0.80rem;
          color: var(--text-dim);
        }

        /* Disclaimer Strip */
        .v2-disclaimer-strip {
          background: rgba(220, 236, 226, 0.75);
          border: 1px solid var(--sage-border);
          border-top: none;
          border-radius: 0 0 16px 16px;
          padding: 8px 20px;
          margin-bottom: 18px;
          font-size: 0.80rem;
          color: var(--primary);
          display: flex;
          align-items: center;
          justify-content: center;
          gap: 8px;
        }

        /* Glass Card & Section Headers */
        .v2-glass-panel {
          background: var(--glass-bg);
          backdrop-filter: blur(18px);
          border: 1px solid var(--glass-border);
          border-radius: 18px;
          box-shadow: var(--glass-shadow);
          padding: 18px 20px;
          margin-bottom: 14px;
        }
        .v2-panel-header {
          display: flex;
          justify-content: space-between;
          align-items: center;
          gap: 10px;
          padding-bottom: 10px;
          margin-bottom: 12px;
          border-bottom: 1px solid rgba(40, 102, 83, 0.10);
        }
        .v2-panel-title {
          margin: 0;
          font-size: 1.0rem;
          font-weight: 700;
          color: var(--foreground);
          display: flex;
          align-items: center;
          gap: 8px;
        }
        .v2-panel-title svg {
          color: var(--primary);
          flex-shrink: 0;
        }
        .v2-section-caption {
          font-size: 0.74rem;
          font-weight: 700;
          text-transform: uppercase;
          letter-spacing: 0.05em;
          color: var(--text-dim);
          margin: 12px 0 6px;
          display: flex;
          align-items: center;
          gap: 7px;
        }
        .v2-section-caption svg {
          color: var(--primary);
          flex-shrink: 0;
        }

        /* Badges */
        .v2-badge {
          display: inline-flex;
          align-items: center;
          gap: 6px;
          padding: 3px 10px;
          border-radius: 9999px;
          font-size: 0.74rem;
          font-weight: 700;
          white-space: nowrap;
        }
        .v2-badge-neutral { background: rgba(220, 236, 226, 0.78); color: var(--text-muted); }
        .v2-badge-success { background: rgba(34, 197, 94, 0.16); color: #15803D; }
        .v2-badge-warn    { background: rgba(245, 158, 11, 0.18); color: #B45309; }
        .v2-badge-danger  { background: rgba(239, 68, 68, 0.18); color: #B91C1C; }

        .v2-status-dot {
          width: 8px;
          height: 8px;
          border-radius: 50%;
          display: inline-block;
        }
        .v2-status-dot.online {
          background: #10B981;
          box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.22);
        }
        .v2-status-dot.warn {
          background: #F59E0B;
          box-shadow: 0 0 0 3px rgba(245, 158, 11, 0.22);
        }

        /* Override Banner DEC-004 */
        .v2-override-banner {
          background: var(--override-bg);
          border: 1.5px solid var(--override-border);
          border-radius: 18px;
          box-shadow: 0 10px 30px rgba(234, 88, 12, 0.10);
          padding: 18px 20px;
          margin-bottom: 16px;
        }
        .v2-override-header {
          display: flex;
          align-items: center;
          flex-wrap: wrap;
          gap: 10px;
          margin-bottom: 10px;
        }
        .v2-override-badge {
          display: inline-flex;
          align-items: center;
          gap: 6px;
          background: var(--override-border);
          color: #fff;
          padding: 3px 10px;
          border-radius: 9999px;
          font-size: 0.73rem;
          font-weight: 700;
        }
        .v2-override-title {
          margin: 0;
          font-size: 1.12rem;
          font-weight: 800;
          color: var(--override-title);
        }
        .v2-override-content {
          font-size: 0.88rem;
          color: var(--override-text);
          line-height: 1.6;
        }
        .v2-override-audit-box {
          background: rgba(255, 255, 255, 0.90);
          border: 1px dashed rgba(234, 88, 12, 0.38);
          border-radius: 12px;
          padding: 10px 14px;
          margin-top: 12px;
          font-size: 0.84rem;
          color: var(--text-muted);
        }
        .v2-override-audit-title {
          font-weight: 700;
          color: var(--override-title);
          margin-bottom: 4px;
          display: flex;
          align-items: center;
          gap: 6px;
        }

        /* Standard Assessment Banner */
        .v2-assessment-banner {
          border-radius: 14px;
          padding: 15px 18px;
          margin-bottom: 14px;
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 12px;
          border: 1px solid transparent;
        }
        .v2-assessment-banner.negative {
          background: rgba(40, 102, 83, 0.10);
          border-color: rgba(40, 102, 83, 0.25);
          color: #1E4E3F;
        }
        .v2-assessment-banner.primary {
          background: rgba(239, 68, 68, 0.10);
          border-color: rgba(239, 68, 68, 0.25);
          color: #991B1B;
        }
        .v2-assessment-banner.compensated {
          background: rgba(245, 158, 11, 0.11);
          border-color: rgba(245, 158, 11, 0.28);
          color: #B45309;
        }
        .v2-banner-caption {
          font-size: 0.72rem;
          text-transform: uppercase;
          font-weight: 700;
          opacity: 0.85;
          display: flex;
          align-items: center;
          gap: 6px;
          margin-bottom: 2px;
        }
        .v2-assessment-title {
          font-size: 1.08rem;
          font-weight: 800;
        }

        /* Key Labs 4-card Summary */
        .v2-key-labs-grid {
          display: grid;
          grid-template-columns: repeat(4, 1fr);
          gap: 12px;
        }
        @media (max-width: 768px) {
          .v2-key-labs-grid {
            grid-template-columns: 1fr 1fr;
          }
        }
        .v2-key-lab-card {
          background: rgba(255, 255, 255, 0.75);
          border: 1px solid rgba(40, 102, 83, 0.14);
          border-radius: 14px;
          padding: 12px 14px;
          display: flex;
          flex-direction: column;
          gap: 2px;
        }
        .v2-key-lab-name {
          font-size: 0.76rem;
          font-weight: 700;
          color: var(--text-dim);
        }
        .v2-key-lab-val {
          font-size: 1.25rem;
          font-weight: 800;
          color: var(--foreground);
        }
        .v2-key-lab-ref {
          font-size: 0.70rem;
          color: var(--text-muted);
        }

        /* Dual-Engine Comparison */
        .v2-dual-engine {
          display: grid;
          grid-template-columns: 1fr 1fr;
          gap: 12px;
          margin-bottom: 14px;
        }
        .v2-engine-box {
          background: rgba(255, 255, 255, 0.74);
          border: 1px solid rgba(40, 102, 83, 0.12);
          border-radius: 14px;
          padding: 12px 14px;
        }
        .v2-engine-name {
          font-size: 0.73rem;
          font-weight: 700;
          text-transform: uppercase;
          color: var(--text-dim);
          letter-spacing: 0.04em;
        }
        .v2-engine-class {
          font-size: 1.05rem;
          font-weight: 800;
          color: var(--foreground);
          margin: 2px 0;
        }
        .v2-engine-meta {
          font-size: 0.77rem;
          color: var(--text-muted);
        }

        /* ML Probabilities Bars */
        .v2-bar-row {
          display: grid;
          grid-template-columns: 130px 1fr 56px;
          align-items: center;
          gap: 10px;
          margin-bottom: 8px;
          font-size: 0.82rem;
        }
        .v2-bar-label {
          font-weight: 600;
          color: var(--text-muted);
        }
        .v2-bar-track {
          height: 9px;
          background: rgba(168, 201, 182, 0.28);
          border-radius: 9999px;
          overflow: hidden;
        }
        .v2-bar-fill {
          height: 100%;
          background: linear-gradient(90deg, var(--sage-green), var(--primary));
          border-radius: 9999px;
        }
        .v2-bar-val {
          font-weight: 700;
          color: var(--foreground);
          text-align: right;
          font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
        }

        /* TreeSHAP Diverging Bipolar Signed Bar Chart */
        .v2-shap-container {
          display: flex;
          flex-direction: column;
          gap: 6px;
        }
        .v2-shap-meta-header {
          display: flex;
          justify-content: space-between;
          align-items: center;
          flex-wrap: wrap;
          gap: 8px;
          font-size: 0.76rem;
          color: var(--text-muted);
          border-bottom: 1px dashed rgba(168, 201, 182, 0.55);
          padding-bottom: 6px;
          margin-bottom: 4px;
        }
        .v2-shap-meta-class {
          font-weight: 700;
          color: var(--primary);
        }
        .v2-shap-axis-guide {
          display: flex;
          justify-content: space-between;
          font-size: 0.70rem;
          color: var(--text-muted);
          padding: 0 112px 0 142px;
          margin-bottom: 2px;
        }
        .v2-shap-row {
          display: grid;
          grid-template-columns: 136px 1fr 108px;
          align-items: center;
          gap: 10px;
          font-size: 0.81rem;
          padding: 3px 0;
        }
        .v2-shap-feature-info {
          display: flex;
          flex-direction: column;
          min-width: 0;
        }
        .v2-shap-feature-name {
          font-weight: 600;
          color: var(--foreground);
          white-space: nowrap;
          overflow: hidden;
          text-overflow: ellipsis;
        }
        .v2-shap-feature-raw {
          font-size: 0.70rem;
          color: var(--text-muted);
        }
        .v2-shap-bipolar-track {
          position: relative;
          height: 13px;
          background: rgba(0, 0, 0, 0.045);
          border-radius: 4px;
          overflow: hidden;
          display: flex;
        }
        .v2-shap-zero-line {
          position: absolute;
          left: 50%;
          top: 0;
          bottom: 0;
          width: 2px;
          background: rgba(40, 102, 83, 0.38);
          z-index: 2;
        }
        .v2-shap-bar-left-container {
          width: 50%;
          height: 100%;
          display: flex;
          justify-content: flex-end;
        }
        .v2-shap-bar-right-container {
          width: 50%;
          height: 100%;
          display: flex;
          justify-content: flex-start;
        }
        .v2-shap-bar-pos {
          height: 100%;
          background: linear-gradient(90deg, #4d8f78, #286653);
          border-radius: 0 3px 3px 0;
        }
        .v2-shap-bar-neg {
          height: 100%;
          background: linear-gradient(90deg, #c05621, #dd6b20);
          border-radius: 3px 0 0 3px;
        }
        .v2-shap-val-box {
          display: flex;
          flex-direction: column;
          align-items: flex-end;
          font-size: 0.75rem;
          line-height: 1.25;
        }
        .v2-shap-val-num {
          font-weight: 700;
          font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
        }
        .v2-shap-val-num.pos { color: #286653; }
        .v2-shap-val-num.neg { color: #c05621; }
        .v2-shap-pct {
          font-size: 0.68rem;
          color: var(--text-muted);
        }
        .v2-shap-disclaimer {
          font-size: 0.70rem;
          color: var(--text-muted);
          font-style: italic;
          margin-top: 6px;
          padding-top: 6px;
          border-top: 1px solid rgba(0, 0, 0, 0.06);
        }

        /* Citations */
        .v2-citation-item {
          background: rgba(255, 255, 255, 0.80);
          border: 1px solid var(--sage-border);
          border-radius: 14px;
          padding: 13px 15px;
          margin-bottom: 10px;
          font-size: 0.86rem;
        }
        .v2-citation-title {
          font-weight: 700;
          color: var(--primary);
          margin-bottom: 4px;
        }
        .v2-citation-doi {
          display: inline-block;
          background: var(--soft-mint);
          color: var(--primary);
          padding: 2px 8px;
          border-radius: 5px;
          font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
          font-size: 0.75rem;
          margin-bottom: 6px;
          word-break: break-all;
        }
        .v2-citation-excerpt {
          color: var(--text-muted);
          line-height: 1.55;
        }

        /* Empty state */
        .v2-empty-state {
          text-align: center;
          padding: 36px 24px;
          color: var(--text-muted);
        }
        .v2-empty-state-title {
          font-size: 1.05rem;
          font-weight: 700;
          color: var(--foreground);
          margin: 10px 0 6px;
        }
        .v2-empty-state-desc {
          font-size: 0.88rem;
          max-width: 520px;
          margin: 0 auto;
          line-height: 1.6;
        }

        /* Tinh chỉnh Widget Streamlit hòa hợp với V2 */
        div[data-testid="stForm"] {
          background: rgba(255, 255, 255, 0.84) !important;
          border: 1px solid var(--glass-border) !important;
          border-radius: 18px !important;
          padding: 16px 18px !important;
          box-shadow: var(--glass-shadow) !important;
        }
        div[data-testid="stTabs"] button[role="tab"] {
          font-weight: 600 !important;
          color: var(--text-dim) !important;
          border-radius: 10px 10px 0 0 !important;
        }
        div[data-testid="stTabs"] button[role="tab"][aria-selected="true"] {
          color: var(--primary) !important;
          font-weight: 700 !important;
        }
        div[data-testid="stExpander"] {
          background: rgba(255, 255, 255, 0.55) !important;
          border: 1px solid var(--sage-border) !important;
          border-radius: 12px !important;
        }
        button[kind="primary"], div[data-testid="stFormSubmitButton"] button {
          background: linear-gradient(135deg, #286653, #1B4538) !important;
          color: #ffffff !important;
          border: none !important;
          border-radius: 10px !important;
          font-weight: 600 !important;
          box-shadow: 0 3px 12px rgba(40, 102, 83, 0.20) !important;
        }
        button[kind="primary"]:hover, div[data-testid="stFormSubmitButton"] button:hover {
          background: linear-gradient(135deg, #1E4E3F, #14352B) !important;
        }
        button[kind="secondary"] {
          background: rgba(220, 236, 226, 0.65) !important;
          color: var(--primary) !important;
          border: 1px solid var(--sage-border) !important;
          border-radius: 10px !important;
          font-weight: 500 !important;
        }
        button[kind="secondary"]:hover {
          background: var(--soft-mint) !important;
          border-color: var(--primary) !important;
        }
        div[data-testid="stChatMessage"] {
          background: rgba(255, 255, 255, 0.88) !important;
          border: 1px solid rgba(40, 102, 83, 0.14) !important;
          border-radius: 14px !important;
          padding: 10px 14px !important;
        }
        </style>
        """
    )


def render_topbar_html(overall_status: str) -> str:
    """Render thanh header V2 gọn gàng, không lộ thông tin quota/dev."""
    is_ready = overall_status.upper() in {"READY", "ONLINE", "OK"}
    status_label = "READY" if overall_status.upper() == "READY" else ("ONLINE" if is_ready else "DEGRADED")
    badge_cls = "v2-badge-success" if is_ready else "v2-badge-warn"
    dot_cls = "online" if is_ready else "warn"

    return clean_html(
        f"""
        <div class="v2-topbar">
          <div class="v2-topbar-left">
            <div class="v2-brand-icon">{SVG_ICONS["brand"]}</div>
            <div>
              <h1 class="v2-brand-title">
                Thyroid-CDSS
                <span class="v2-version-pill">Lâm sàng &amp; Nghiên cứu</span>
              </h1>
              <p class="v2-subtitle">Hệ thống hỗ trợ phân loại suy giáp dựa trên C5.0, Machine Learning, Hybrid RAG và LLM</p>
            </div>
          </div>
          <div>
            <span class="v2-badge {badge_cls}">
              {SVG_ICONS["wifi"]}
              <span class="v2-status-dot {dot_cls}"></span>
              <span>Hệ thống: {html.escape(status_label)}</span>
            </span>
          </div>
        </div>
        <div class="v2-disclaimer-strip">
          {SVG_ICONS["alert"]}
          <span>Hệ thống phục vụ mục đích nghiên cứu và học tập lâm sàng, không thay thế chẩn đoán hoặc chỉ định điều trị của bác sĩ chuyên khoa.</span>
        </div>
        """
    )


def render_section_header_html(title: str, icon_name: str, badge_html: str = "") -> str:
    """Render tiêu đề card/section có SVG icon tối giản."""
    icon_svg = SVG_ICONS.get(icon_name, SVG_ICONS["info"])
    return clean_html(
        f"""
        <div class="v2-panel-header">
          <div class="v2-panel-title">{icon_svg}<span>{html.escape(title)}</span></div>
          <div>{badge_html}</div>
        </div>
        """
    )


def render_section_caption_html(caption: str, icon_name: str) -> str:
    """Render nhãn phân nhóm nhỏ có SVG icon."""
    icon_svg = SVG_ICONS.get(icon_name, SVG_ICONS["info"])
    return clean_html(
        f'<div class="v2-section-caption">{icon_svg}<span>{html.escape(caption)}</span></div>'
    )


def render_empty_workspace_html() -> str:
    """Render màn hình chờ khi chưa phân tích ca bệnh nào."""
    return clean_html(
        f"""
        <div class="v2-glass-panel v2-empty-state">
          <div style="color: var(--primary);">{SVG_ICONS["patient"]}</div>
          <div class="v2-empty-state-title">Chưa có kết quả phân tích ca bệnh</div>
          <div class="v2-empty-state-desc">
            Chọn một <strong>Ca bệnh mẫu đối chiếu</strong> hoặc nhập các chỉ số xét nghiệm huyết thanh ở cột bên trái,
            sau đó nhấn <strong>"▶ Phân tích ca bệnh"</strong> để chạy đồng thời C5.0 Rule Engine, Machine Learning (TreeSHAP),
            truy xuất y văn RAG và diễn giải lâm sàng.
          </div>
        </div>
        """
    )


def render_override_banner_html(response: CDSSResponse) -> str:
    """Render banner cảnh báo an toàn lâm sàng DEC-004 khi nghi ngờ suy giáp trung ương."""
    title = html.escape(
        response.final_clinical_assessment or "Nghi ngờ suy giáp trung ương — Cần đánh giá thêm"
    )
    rules_str = ", ".join(str(r) for r in response.triggered_rule_ids) if response.triggered_rule_ids else "5"
    pred_label = html.escape(response.predicted_class or "negative")
    note = html.escape(
        response.out_of_scope_note
        or (
            "Suy giáp trung ương nằm ngoài phạm vi phân loại 3 lớp của mô hình Allhypo. "
            "Nhãn negative của C5.0 chỉ thể hiện không có suy giáp nguyên phát, KHÔNG đồng nghĩa bình giáp."
        )
    )
    tsh_val = format_lab_value(response.features_snapshot.get("TSH"))
    return clean_html(
        f"""
        <div class="v2-override-banner">
          <div class="v2-override-header">
            <span class="v2-override-badge">{SVG_ICONS["shield"]} Cảnh báo An toàn Lâm sàng (DEC-004)</span>
            <h3 class="v2-override-title">{title}</h3>
          </div>
          <div class="v2-override-content">
            Phát hiện bất thường sinh hóa: TSH không tăng tương xứng (TSH = {tsh_val} mU/L &le; 6.0 mU/L) trong khi TT4 hoặc FTI giảm thấp.
            Bệnh cảnh này không phù hợp với suy giáp nguyên phát mà gợi ý suy giáp trung ương (tổn thương tuyến yên hoặc vùng dưới đồi) theo Hướng dẫn ETA 2018.
          </div>
          <div class="v2-override-audit-box">
            <div class="v2-override-audit-title">{SVG_ICONS["info"]} Chi tiết mô hình &amp; Giới hạn ngoài phạm vi</div>
            <div>
              Bộ quy tắc C5.0 phân loại nhãn <strong>{pred_label}</strong> theo Luật #{html.escape(rules_str)}.
              <br/><span style="color: var(--override-title); font-weight: 600;">Giới hạn mô hình:</span> {note}
            </div>
          </div>
        </div>
        """
    )


def render_standard_assessment_banner_html(response: CDSSResponse) -> str:
    """Render khung kết luận lâm sàng tiêu chuẩn cho Tab 1."""
    pred_class = (response.predicted_class or "negative").lower()
    banner_cls = pred_class if pred_class in {"negative", "primary", "compensated"} else "negative"
    badge_cls = (
        "v2-badge-success"
        if pred_class == "negative"
        else ("v2-badge-danger" if pred_class == "primary" else "v2-badge-warn")
    )
    title = html.escape(response.final_clinical_assessment or response.class_display_name or "Bình giáp / Không suy giáp")
    return clean_html(
        f"""
        <div class="v2-assessment-banner {banner_cls}">
          <div>
            <div class="v2-banner-caption">{SVG_ICONS["check"]} Kết quả phân tích &amp; Đánh giá lâm sàng</div>
            <div class="v2-assessment-title">{title}</div>
          </div>
          <span class="v2-badge {badge_cls}">{html.escape(pred_class.upper())}</span>
        </div>
        """
    )


def render_key_labs_html(response: CDSSResponse, analysis_id: str) -> str:
    """Render 4 thẻ tóm tắt chỉ số xét nghiệm chính (TSH, TT4, FTI, T3)."""
    snap = response.features_snapshot or {}
    tsh_str = format_lab_value(snap.get("TSH"))
    tt4_str = format_lab_value(snap.get("TT4"))
    fti_str = format_lab_value(snap.get("FTI"))
    t3_str = format_lab_value(snap.get("T3"))

    badge_html = f'<span class="v2-badge v2-badge-neutral" style="font-family: monospace;">{html.escape(analysis_id)}</span>'
    header = render_section_header_html("Tóm tắt chỉ số xét nghiệm chính", "lab", badge_html)
    return clean_html(
        f"""
        <div class="v2-glass-panel">
          {header}
          <div class="v2-key-labs-grid">
            <div class="v2-key-lab-card">
              <span class="v2-key-lab-name">TSH</span>
              <span class="v2-key-lab-val">{tsh_str}</span>
              <span class="v2-key-lab-ref">0.4 – 4.0 mU/L</span>
            </div>
            <div class="v2-key-lab-card">
              <span class="v2-key-lab-name">TT4</span>
              <span class="v2-key-lab-val">{tt4_str}</span>
              <span class="v2-key-lab-ref">60 – 150 nmol/L</span>
            </div>
            <div class="v2-key-lab-card">
              <span class="v2-key-lab-name">FTI</span>
              <span class="v2-key-lab-val">{fti_str}</span>
              <span class="v2-key-lab-ref">65 – 150</span>
            </div>
            <div class="v2-key-lab-card">
              <span class="v2-key-lab-name">T3</span>
              <span class="v2-key-lab-val">{t3_str}</span>
              <span class="v2-key-lab-ref">1.2 – 3.1 nmol/L</span>
            </div>
          </div>
        </div>
        """
    )


def render_overview_brief_html(response: CDSSResponse) -> str:
    """Render card Nhận định sơ bộ ở Tab 1."""
    if response.safety_override:
        badge_html = '<span class="v2-badge v2-badge-warn">Cảnh báo DEC-004</span>'
        tsh_val = format_lab_value(response.features_snapshot.get("TSH"))
        brief = (
            f"Bệnh nhân có TSH không tăng ({tsh_val} mU/L) nhưng TT4/FTI giảm thấp. "
            "Hệ thống kích hoạt cảnh báo suy giáp trung ương (DEC-004) nhằm đề phòng biến chứng suy thượng thận cấp."
        )
    else:
        badge_html = '<span class="v2-badge v2-badge-success">Hoàn tất phân tích</span>'
        assess = html.escape(response.final_clinical_assessment or response.class_display_name or "Bình giáp")
        brief = (
            f"Ca bệnh được đánh giá thuộc nhóm <strong>{assess}</strong>. "
            "Kiểm tra chi tiết diễn giải ở Tab <em>'Hiểu về kết quả'</em> và phân tích TreeSHAP ở Tab <em>'Chi tiết mô hình &amp; SHAP'</em>."
        )

    header = render_section_header_html("Nhận định sơ bộ", "check", badge_html)
    return clean_html(
        f"""
        <div class="v2-glass-panel">
          {header}
          <div style="font-size: 0.91rem; line-height: 1.7; color: var(--foreground);">{brief}</div>
        </div>
        """
    )


def render_dual_engine_html(response: CDSSResponse) -> str:
    """Render đối chiếu C5.0 Rule Engine vs Machine Learning."""
    status = response.consistency_status or "UNVERIFIED"
    if status == "AGREEMENT":
        cons_badge = '<span class="v2-badge v2-badge-success">ĐỒNG THUẬN (AGREEMENT)</span>'
    elif status == "DISAGREEMENT":
        cons_badge = '<span class="v2-badge v2-badge-warn">MÂU THUẪN (DISAGREEMENT)</span>'
    else:
        cons_badge = '<span class="v2-badge v2-badge-neutral">CHƯA KIỂM CHỨNG</span>'

    c5_cls = html.escape((response.predicted_class or "—").upper())
    if response.triggered_rule_ids:
        rules_str = ", ".join(f"#{r}" for r in response.triggered_rule_ids)
    elif response.is_default:
        rules_str = "Default Fallback"
    else:
        rules_str = "—"

    ml_cls = html.escape((response.ml_predicted_class or "—").upper())
    ml_meta = html.escape(response.ml_model_name or "Chưa có dự đoán")
    header = render_section_header_html("Đối chiếu thuật toán (C5.0 & Machine Learning)", "compare", cons_badge)

    return clean_html(
        f"""
        <div class="v2-glass-panel">
          {header}
          <div class="v2-dual-engine">
            <div class="v2-engine-box">
              <div class="v2-engine-name">Rule Engine (C5.0)</div>
              <div class="v2-engine-class">{c5_cls}</div>
              <div class="v2-engine-meta">Luật C5.0: {html.escape(rules_str)}</div>
            </div>
            <div class="v2-engine-box">
              <div class="v2-engine-name">Machine Learning</div>
              <div class="v2-engine-class">{ml_cls}</div>
              <div class="v2-engine-meta">{ml_meta}</div>
            </div>
          </div>
          {render_ml_probabilities_html(response)}
        </div>
        """
    )


def render_ml_probabilities_html(response: CDSSResponse) -> str:
    """Render thanh xác suất phân lớp Machine Learning."""
    probs = response.ml_probabilities or {}
    caption = render_section_caption_html("Xác suất phân lớp Machine Learning", "chart")
    if not probs:
        return clean_html(
            f"""
            {caption}
            <div style="color: var(--text-dim); font-style: italic; font-size: 0.84rem; padding: 8px 0;">
              Chưa có xác suất phân lớp.
            </div>
            """
        )

    rows = []
    for cls_name, prob in probs.items():
        pct = max(0.0, min(100.0, float(prob) * 100.0))
        rows.append(
            f'<div class="v2-bar-row">'
            f'<span class="v2-bar-label">{html.escape(str(cls_name))}</span>'
            f'<div class="v2-bar-track"><div class="v2-bar-fill" style="width: {pct:.1f}%;"></div></div>'
            f'<span class="v2-bar-val">{pct:.1f}%</span>'
            f'</div>'
        )
    return clean_html(f"{caption}\n" + "\n".join(rows))


def render_shap_bipolar_html(response: CDSSResponse) -> str:
    """Render biểu đồ TreeSHAP Diverging Bipolar Signed Bars (đồng bộ frontend_v2/app.js)."""
    badge = '<span class="v2-badge v2-badge-neutral">Top Contributors</span>'
    header = render_section_header_html("Yếu tố ảnh hưởng đến dự đoán (SHAP)", "chart", badge)

    feats = response.ml_top_features or []
    if not feats or response.ml_xai_status == "UNAVAILABLE":
        return clean_html(
            f"""
            <div class="v2-glass-panel">
              {header}
              <div style="color: var(--text-dim); font-style: italic; font-size: 0.85rem; padding: 12px 0;">
                Dữ liệu giải thích SHAP hiện chưa khả dụng cho ca bệnh này.
              </div>
            </div>
            """
        )

    exp_class = str(response.ml_explained_class or response.ml_predicted_class or "Dự đoán")
    base_val = f"{float(response.ml_expected_value):.2f}" if response.ml_expected_value is not None else "N/A"
    xai_method = str(response.ml_xai_method or "TreeSHAP")

    max_abs = max(
        [abs(float(f.get("signed_shap") if f.get("signed_shap") is not None else (f.get("importance") or 0.0))) for f in feats]
        + [0.001]
    )

    row_blocks: list[str] = []
    for feat in feats:
        fname = str(feat.get("feature", ""))
        raw_val = feat.get("raw_value")
        val = float(feat.get("signed_shap") if feat.get("signed_shap") is not None else (feat.get("importance") or 0.0))
        is_pos = val >= 0
        bar_width = min(100.0, max(4.0, (abs(val) / max_abs) * 100.0))
        raw_display = f"Số đo: {html.escape(str(raw_val))}" if raw_val is not None else "Chưa đo"
        sign_str = f"+{val:.3f}" if is_pos else f"{val:.3f}"
        norm_pct = feat.get("normalized_pct")
        pct_text = f"|SHAP|: {float(norm_pct):.1f}%" if norm_pct is not None else "log-odds"

        bar_left = f'<div class="v2-shap-bar-neg" style="width: {bar_width:.1f}%;"></div>' if not is_pos else ""
        bar_right = f'<div class="v2-shap-bar-pos" style="width: {bar_width:.1f}%;"></div>' if is_pos else ""
        val_cls = "pos" if is_pos else "neg"

        row_blocks.append(
            f'<div class="v2-shap-row">'
            f'<div class="v2-shap-feature-info">'
            f'<span class="v2-shap-feature-name" title="{html.escape(fname)}">{html.escape(fname)}</span>'
            f'<span class="v2-shap-feature-raw">{raw_display}</span>'
            f'</div>'
            f'<div class="v2-shap-bipolar-track">'
            f'<div class="v2-shap-zero-line"></div>'
            f'<div class="v2-shap-bar-left-container">{bar_left}</div>'
            f'<div class="v2-shap-bar-right-container">{bar_right}</div>'
            f'</div>'
            f'<div class="v2-shap-val-box">'
            f'<span class="v2-shap-val-num {val_cls}">{sign_str}</span>'
            f'<span class="v2-shap-pct">{pct_text}</span>'
            f'</div>'
            f'</div>'
        )

    rows_html = "\n".join(row_blocks)
    return clean_html(
        f"""
        <div class="v2-glass-panel">
          {header}
          <div class="v2-shap-container">
            <div class="v2-shap-meta-header">
              <span>Phương pháp: <strong>{html.escape(xai_method)}</strong></span>
              <span>Lớp giải thích: <span class="v2-shap-meta-class">{html.escape(exp_class.upper())}</span> (Base E[f]: {html.escape(base_val)})</span>
            </div>
            <div class="v2-shap-axis-guide">
              <span>&larr; Giảm nguy cơ</span>
              <span>Tăng nguy cơ &rarr;</span>
            </div>
            {rows_html}
            <div class="v2-shap-disclaimer">
              * Thanh bar thể hiện giá trị TreeSHAP có dấu (Log-Odds Margin) đẩy quyết định về phía lớp {html.escape(exp_class)}.
              Giá trị % là tỷ trọng độ lớn đóng góp (|SHAP| magnitude), không phải xác suất chẩn đoán.
            </div>
          </div>
        </div>
        """
    )


def get_display_citations(response: CDSSResponse) -> list[dict[str, str]]:
    """Chuẩn hóa danh sách trích dẫn RAG từ `citations` hoặc fallback sang `rag_evidences`."""
    items: list[dict[str, str]] = []
    if response.citations:
        for c in response.citations:
            items.append(
                {
                    "title": str(c.get("title") or c.get("source_title") or "Tài liệu Y khoa"),
                    "doi_or_url": str(c.get("doi_or_url") or ""),
                    "text": str(c.get("text") or c.get("citation_text") or ""),
                }
            )
    elif response.rag_evidences:
        for ev in response.rag_evidences:
            src = str(ev.get("source_document") or "Tài liệu Y khoa")
            sec = str(ev.get("section") or "")
            title = f"{src} - {sec}" if sec else src
            cits = ev.get("citations") or []
            doi = str(cits[0]) if cits else ""
            content = str(ev.get("content") or "")
            snippet = content[:260] + "..." if len(content) > 260 else content
            items.append({"title": title, "doi_or_url": doi, "text": snippet})
    return items


def render_citations_html(response: CDSSResponse) -> str:
    """Render danh sách tài liệu y văn trích dẫn từ RAG ở Tab 4."""
    items = get_display_citations(response)
    badge = f'<span class="v2-badge v2-badge-neutral">{len(items)} nguồn</span>'
    header = render_section_header_html("Tài liệu y văn trích dẫn từ kho tri thức RAG", "book", badge)

    if not items:
        return clean_html(
            f"""
            <div class="v2-glass-panel">
              {header}
              <div style="color: var(--text-dim); font-style: italic; font-size: 0.85rem; padding: 12px 0;">
                Chưa có trích đoạn y văn từ kho tri thức RAG.
              </div>
            </div>
            """
        )

    cards: list[str] = []
    for idx, item in enumerate(items, 1):
        doi_html = (
            f'<span class="v2-citation-doi">{html.escape(item["doi_or_url"])}</span>'
            if item["doi_or_url"]
            else ""
        )
        cards.append(
            f'<div class="v2-citation-item">'
            f'<div class="v2-citation-title">[{idx}] {html.escape(item["title"])}</div>'
            f'{doi_html}'
            f'<div class="v2-citation-excerpt">{html.escape(item["text"])}</div>'
            f'</div>'
        )

    return clean_html(
        f"""
        <div class="v2-glass-panel">
          {header}
          {"".join(cards)}
        </div>
        """
    )
