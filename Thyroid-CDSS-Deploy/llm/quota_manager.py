"""Quản lý hạn mức (QuotaManager) cho Cloud LLM Free Tier (Groq / Gemini)."""

from __future__ import annotations

import json
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

_DEFAULT_USAGE_FILE = Path(tempfile.gettempdir()) / "thyroid_cdss_quota_usage.json"


class QuotaManager:
    """Theo dõi input/output tokens, requests theo ngày và khóa khi vượt ngân sách."""

    def __init__(
        self,
        usage_file: Path | str | None = None,
        daily_token_budget: int = 150_000,
    ) -> None:
        if daily_token_budget <= 0:
            raise ValueError("daily_token_budget phải > 0.")
        self.usage_file = Path(usage_file) if usage_file is not None else _DEFAULT_USAGE_FILE
        self.daily_token_budget = int(daily_token_budget)
        self._lock = threading.Lock()
        self._state = self._load_or_init()

    @staticmethod
    def _today_str() -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")

    def _empty_state(self, date_str: str) -> dict[str, Any]:
        return {
            "date": date_str,
            "daily_token_budget": self.daily_token_budget,
            "total_tokens": 0,
            "input_tokens": 0,
            "output_tokens": 0,
            "total_requests": 0,
            "providers": {},
        }

    def _load_or_init(self) -> dict[str, Any]:
        today = self._today_str()
        if self.usage_file.exists():
            try:
                data = json.loads(self.usage_file.read_text(encoding="utf-8"))
                if isinstance(data, dict) and data.get("date") == today:
                    data["daily_token_budget"] = self.daily_token_budget
                    return data
            except Exception:
                pass
        state = self._empty_state(today)
        self._save_state(state)
        return state

    def _save_state(self, state: dict[str, Any]) -> None:
        self.usage_file.parent.mkdir(parents=True, exist_ok=True)
        self.usage_file.write_text(
            json.dumps(state, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def _ensure_today(self) -> None:
        today = self._today_str()
        if self._state.get("date") != today:
            self._state = self._empty_state(today)
            self._save_state(self._state)

    def can_consume(self, estimated_tokens: int = 0) -> bool:
        """Kiểm tra ngân sách ngày còn đủ cho yêu cầu ước tính hay không."""
        with self._lock:
            self._ensure_today()
            used = int(self._state.get("total_tokens", 0))
            if used >= self.daily_token_budget:
                return False
            return (used + max(0, int(estimated_tokens))) <= self.daily_token_budget

    def record_usage(
        self,
        provider: str,
        model: str,
        input_tokens: int,
        output_tokens: int,
    ) -> dict[str, Any]:
        """Ghi nhận lượng token và số request thực tế, lưu bền vững ra JSON."""
        in_tok = max(0, int(input_tokens))
        out_tok = max(0, int(output_tokens))
        tot_tok = in_tok + out_tok

        with self._lock:
            self._ensure_today()
            self._state["input_tokens"] = int(self._state.get("input_tokens", 0)) + in_tok
            self._state["output_tokens"] = int(self._state.get("output_tokens", 0)) + out_tok
            self._state["total_tokens"] = int(self._state.get("total_tokens", 0)) + tot_tok
            self._state["total_requests"] = int(self._state.get("total_requests", 0)) + 1

            providers = self._state.setdefault("providers", {})
            prov_entry = providers.setdefault(provider, {})
            model_entry = prov_entry.setdefault(
                model,
                {"requests": 0, "input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
            )
            model_entry["requests"] += 1
            model_entry["input_tokens"] += in_tok
            model_entry["output_tokens"] += out_tok
            model_entry["total_tokens"] += tot_tok

            self._save_state(self._state)
            return self._build_status_unlocked()

    def _build_status_unlocked(self) -> dict[str, Any]:
        used = int(self._state.get("total_tokens", 0))
        remaining = max(0, self.daily_token_budget - used)
        pct = round((used / self.daily_token_budget) * 100.0, 2) if self.daily_token_budget > 0 else 0.0
        return {
            "date": self._state["date"],
            "daily_token_budget": self.daily_token_budget,
            "total_tokens": used,
            "remaining_tokens": remaining,
            "input_tokens": int(self._state.get("input_tokens", 0)),
            "output_tokens": int(self._state.get("output_tokens", 0)),
            "total_requests": int(self._state.get("total_requests", 0)),
            "usage_pct": pct,
            "is_exhausted": used >= self.daily_token_budget,
            "providers": self._state.get("providers", {}),
        }

    def get_status(self) -> dict[str, Any]:
        """Trả về trạng thái hạn mức hiện tại cho API Usage Dashboard."""
        with self._lock:
            self._ensure_today()
            return self._build_status_unlocked()
