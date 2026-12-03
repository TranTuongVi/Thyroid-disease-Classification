"""Cấu hình cho module LLM (`llm/config.py`), hỗ trợ Streamlit Secrets, Cloud Free Tier (Gemini/Groq) và Template."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

try:
    from dotenv import load_dotenv

    load_dotenv(dotenv_path=Path(__file__).resolve().parent.parent / ".env", override=False)
except ImportError:
    pass

LLMMode = Literal["auto", "cloud", "gemini", "groq", "template", "mock"]
CloudProvider = Literal["gemini", "groq", "mock", "template"]

_VALID_MODES = {"auto", "cloud", "gemini", "groq", "template", "mock"}
_VALID_PROVIDERS = {"gemini", "groq", "mock", "template"}


def _read_secret_or_env(key: str, default: str = "") -> str:
    """Đọc cấu hình ưu tiên `st.secrets` khi chạy trong Streamlit, fallback `os.getenv`."""
    try:
        import streamlit as st
        from streamlit.runtime import exists as st_runtime_exists

        if st_runtime_exists():
            secrets = getattr(st, "secrets", None)
            if secrets is not None and key in secrets:
                val = secrets[key]
                if val is not None:
                    text = str(val).strip()
                    if text:
                        return text
    except Exception:
        pass

    env_val = os.getenv(key)
    if env_val is not None:
        return env_val.strip()
    return default


@dataclass(frozen=True)
class LLMConfig:
    """Cấu hình hoạt động cho tầng sinh diễn giải LLM."""

    mode: LLMMode = "auto"
    temperature: float = 0.1
    top_p: float = 0.9
    max_tokens: int = 768
    request_timeout: float = 30.0
    rag_top_k: int = 2
    include_rag_references: bool = False

    # Cấu hình Cloud LLM Free Tier
    cloud_provider: CloudProvider = "gemini"
    cloud_model_gemini: str = "gemini-3.1-flash-lite"
    cloud_model_groq: str = "llama-3.3-70b-versatile"
    daily_token_budget: int = 150_000
    max_output_tokens: int = 768
    use_mock: bool = False
    gemini_api_key: str = ""
    groq_api_key: str = ""

    @classmethod
    def from_env(cls) -> LLMConfig:
        """Khởi tạo cấu hình từ `st.secrets` hoặc biến môi trường / `.env`."""
        mode_str = _read_secret_or_env("LLM_MODE", "auto").lower()
        if mode_str not in _VALID_MODES:
            mode_str = "auto"

        cloud_provider_str = (
            _read_secret_or_env("CLOUD_PROVIDER")
            or _read_secret_or_env("CLOUD_LLM_PROVIDER")
            or "gemini"
        ).lower()
        if cloud_provider_str not in _VALID_PROVIDERS:
            cloud_provider_str = "gemini"

        gemini_model = _read_secret_or_env("CLOUD_MODEL_GEMINI", "gemini-3.1-flash-lite")
        groq_model = _read_secret_or_env("CLOUD_MODEL_GROQ", "llama-3.3-70b-versatile")
        gemini_key = _read_secret_or_env("GEMINI_API_KEY", "")
        groq_key = _read_secret_or_env("GROQ_API_KEY", "")
        use_mock = _read_secret_or_env("LLM_USE_MOCK", "").lower() in {"1", "true", "yes"}

        try:
            temp = float(_read_secret_or_env("LLM_TEMPERATURE", "0.1"))
        except ValueError:
            temp = 0.1

        try:
            timeout = float(_read_secret_or_env("LLM_TIMEOUT", "30.0"))
        except ValueError:
            timeout = 30.0

        try:
            budget = int(_read_secret_or_env("DAILY_TOKEN_BUDGET", "150000"))
        except ValueError:
            budget = 150_000

        try:
            max_out = int(_read_secret_or_env("MAX_OUTPUT_TOKENS", "768"))
        except ValueError:
            max_out = 768

        return cls(
            mode=mode_str,  # type: ignore[arg-type]
            temperature=temp,
            request_timeout=timeout,
            cloud_provider=cloud_provider_str,  # type: ignore[arg-type]
            cloud_model_gemini=gemini_model,
            cloud_model_groq=groq_model,
            daily_token_budget=budget,
            max_output_tokens=max_out,
            use_mock=use_mock,
            gemini_api_key=gemini_key,
            groq_api_key=groq_key,
        )
