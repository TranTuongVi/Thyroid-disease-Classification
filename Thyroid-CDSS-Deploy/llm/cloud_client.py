"""Cloud LLM Clients (Groq, Gemini, Mock) cho tầng sinh diễn giải Thyroid-CDSS.

Thiết kế an toàn Free Tier:
- Không retry dồn dập khi gặp HTTP 429 (`RateLimitError`) hoặc lỗi mạng (`CloudAPIError`),
  để `ThyroidExplainer` chuyển ngay sang `TemplateExplainer` (0 token).
- Hỗ trợ cả non-streaming và SSE token streaming kèm thống kê token thực tế/ước tính.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any, Generator, Optional

import httpx


class RateLimitError(RuntimeError):
    """Ngoại lệ khi Cloud API trả về HTTP 429 (vượt giới hạn tần suất/quota)."""


class CloudAPIError(RuntimeError):
    """Ngoại lệ khi mất kết nối, timeout hoặc lỗi HTTP từ Cloud API."""


@dataclass(frozen=True)
class CloudResponse:
    """Phản hồi chuẩn hóa từ Cloud LLM."""

    content: str
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    latency_ms: float
    is_estimated_tokens: bool = False


class BaseCloudClient:
    """Giao diện chung cho các Cloud LLM Client."""

    provider: str = "base"
    model: str = "unknown"

    def is_available(self) -> bool:
        return False

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = 768,
        temperature: float = 0.1,
    ) -> CloudResponse:
        raise NotImplementedError

    def stream(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = 350,
        temperature: float = 0.1,
    ) -> Generator[dict[str, Any], None, None]:
        raise NotImplementedError


def _estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4) if text else 0


class GroqClient(BaseCloudClient):
    """Client giao tiếp Groq OpenAI-compatible API (`https://api.groq.com/openai/v1/chat/completions`)."""

    API_URL = "https://api.groq.com/openai/v1/chat/completions"

    def __init__(
        self,
        api_key: str,
        model: str = "llama-3.3-70b-versatile",
        timeout: float = 30.0,
    ) -> None:
        self.provider = "groq"
        self.api_key = api_key.strip()
        self.model = model
        self.timeout = timeout

    def is_available(self) -> bool:
        return bool(self.api_key)

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = 768,
        temperature: float = 0.1,
    ) -> CloudResponse:
        if not self.is_available():
            raise CloudAPIError("Chưa cấu hình GROQ_API_KEY.")

        t0 = time.perf_counter()
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(self.API_URL, headers=self._headers(), json=payload)
        except httpx.TimeoutException as exc:
            raise CloudAPIError(f"Groq timeout: {exc}") from exc
        except httpx.HTTPError as exc:
            raise CloudAPIError(f"Lỗi kết nối Groq: {exc}") from exc

        if resp.status_code == 429:
            raise RateLimitError("Groq HTTP 429: Vượt giới hạn tốc độ hoặc quota.")
        if resp.status_code != 200:
            raise CloudAPIError(f"Groq HTTP {resp.status_code}: {resp.text[:200]}")

        data = resp.json()
        content = (data.get("choices") or [{}])[0].get("message", {}).get("content", "").strip()
        if not content:
            raise CloudAPIError("Groq trả về nội dung rỗng.")

        usage = data.get("usage") or {}
        in_tok = int(usage.get("prompt_tokens") or _estimate_tokens(system_prompt + user_prompt))
        out_tok = int(usage.get("completion_tokens") or _estimate_tokens(content))
        is_est = "prompt_tokens" not in usage or "completion_tokens" not in usage

        return CloudResponse(
            content=content,
            provider=self.provider,
            model=self.model,
            input_tokens=in_tok,
            output_tokens=out_tok,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            is_estimated_tokens=is_est,
        )

    def stream(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = 350,
        temperature: float = 0.1,
    ) -> Generator[dict[str, Any], None, None]:
        if not self.is_available():
            raise CloudAPIError("Chưa cấu hình GROQ_API_KEY.")

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
        }
        collected: list[str] = []
        usage_info: Optional[dict[str, Any]] = None

        try:
            with httpx.Client(timeout=httpx.Timeout(self.timeout, read=60.0)) as client:
                with client.stream("POST", self.API_URL, headers=self._headers(), json=payload) as resp:
                    if resp.status_code == 429:
                        raise RateLimitError("Groq HTTP 429: Vượt giới hạn tốc độ hoặc quota.")
                    if resp.status_code != 200:
                        raise CloudAPIError(f"Groq HTTP {resp.status_code}")

                    for line in resp.iter_lines():
                        if not line or not line.startswith("data:"):
                            continue
                        raw_data = line[5:].strip()
                        if raw_data == "[DONE]":
                            break
                        chunk = json.loads(raw_data)
                        delta = (chunk.get("choices") or [{}])[0].get("delta", {}).get("content")
                        if delta:
                            collected.append(delta)
                            yield {"type": "token", "text": delta}
                        if chunk.get("usage"):
                            usage_info = chunk["usage"]
                        elif (chunk.get("x_groq") or {}).get("usage"):
                            usage_info = chunk["x_groq"]["usage"]
        except (RateLimitError, CloudAPIError):
            raise
        except httpx.TimeoutException as exc:
            raise CloudAPIError(f"Groq stream timeout: {exc}") from exc
        except httpx.HTTPError as exc:
            raise CloudAPIError(f"Lỗi kết nối Groq stream: {exc}") from exc

        full_text = "".join(collected)
        in_tok = int((usage_info or {}).get("prompt_tokens") or _estimate_tokens(system_prompt + user_prompt))
        out_tok = int((usage_info or {}).get("completion_tokens") or _estimate_tokens(full_text))
        yield {
            "type": "usage",
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "is_estimated": usage_info is None,
        }


class GeminiClient(BaseCloudClient):
    """Client giao tiếp Google Gemini qua OpenAI-compatible API (`https://generativelanguage.googleapis.com/v1beta/openai/chat/completions`)."""

    API_URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-3.1-flash-lite",
        timeout: float = 30.0,
    ) -> None:
        self.provider = "gemini"
        self.api_key = api_key.strip()
        self.model = model
        self.timeout = timeout

    def is_available(self) -> bool:
        return bool(self.api_key)

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = 768,
        temperature: float = 0.1,
    ) -> CloudResponse:
        if not self.is_available():
            raise CloudAPIError("Chưa cấu hình GEMINI_API_KEY.")

        t0 = time.perf_counter()
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }

        last_error = None
        resp = None
        for attempt in range(2):
            try:
                with httpx.Client(timeout=self.timeout) as client:
                    resp = client.post(self.API_URL, headers=self._headers(), json=payload)
                if resp.status_code == 503 and attempt == 0:
                    time.sleep(1.5)
                    continue
                break
            except (httpx.TimeoutException, httpx.HTTPError) as exc:
                last_error = exc
                if attempt == 0:
                    time.sleep(1.0)
                    continue
                raise CloudAPIError(f"Lỗi kết nối Gemini: {exc}") from exc

        if resp is None:
            raise CloudAPIError(f"Lỗi kết nối Gemini: {last_error}")

        if resp.status_code == 429:
            raise RateLimitError("Gemini HTTP 429: Vượt giới hạn tốc độ hoặc quota Free Tier.")
        if resp.status_code != 200:
            raise CloudAPIError(f"Gemini HTTP {resp.status_code}: {resp.text[:200]}")

        data = resp.json()
        content = (data.get("choices") or [{}])[0].get("message", {}).get("content", "").strip()
        if not content:
            raise CloudAPIError("Gemini trả về nội dung rỗng.")

        usage = data.get("usage") or {}
        in_tok = int(usage.get("prompt_tokens") or _estimate_tokens(system_prompt + user_prompt))
        out_tok = int(usage.get("completion_tokens") or _estimate_tokens(content))
        is_est = "prompt_tokens" not in usage or "completion_tokens" not in usage

        return CloudResponse(
            content=content,
            provider=self.provider,
            model=self.model,
            input_tokens=in_tok,
            output_tokens=out_tok,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            is_estimated_tokens=is_est,
        )

    def stream(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = 350,
        temperature: float = 0.1,
    ) -> Generator[dict[str, Any], None, None]:
        if not self.is_available():
            raise CloudAPIError("Chưa cấu hình GEMINI_API_KEY.")

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
        }
        collected: list[str] = []
        usage_info: Optional[dict[str, Any]] = None

        try:
            with httpx.Client(timeout=httpx.Timeout(self.timeout, read=60.0)) as client:
                with client.stream("POST", self.API_URL, headers=self._headers(), json=payload) as resp:
                    if resp.status_code == 429:
                        raise RateLimitError("Gemini HTTP 429: Vượt giới hạn tốc độ hoặc quota Free Tier.")
                    if resp.status_code != 200:
                        raise CloudAPIError(f"Gemini HTTP {resp.status_code}")

                    for line in resp.iter_lines():
                        if not line or not line.startswith("data:"):
                            continue
                        raw_data = line[5:].strip()
                        if raw_data == "[DONE]":
                            break
                        chunk = json.loads(raw_data)
                        delta = (chunk.get("choices") or [{}])[0].get("delta", {}).get("content")
                        if delta:
                            collected.append(delta)
                            yield {"type": "token", "text": delta}
                        if chunk.get("usage"):
                            usage_info = chunk["usage"]
        except (RateLimitError, CloudAPIError):
            raise
        except httpx.TimeoutException as exc:
            raise CloudAPIError(f"Gemini stream timeout: {exc}") from exc
        except httpx.HTTPError as exc:
            raise CloudAPIError(f"Lỗi kết nối Gemini stream: {exc}") from exc

        full_text = "".join(collected)
        in_tok = int((usage_info or {}).get("prompt_tokens") or _estimate_tokens(system_prompt + user_prompt))
        out_tok = int((usage_info or {}).get("completion_tokens") or _estimate_tokens(full_text))
        yield {
            "type": "usage",
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "is_estimated": usage_info is None,
        }


class MockCloudClient(BaseCloudClient):
    """Client giả lập 0 token phục vụ kiểm thử và phát triển ngoại tuyến."""

    def __init__(self, provider: str = "mock", model: str = "mock-clinical-v1") -> None:
        self.provider = provider
        self.model = model

    def is_available(self) -> bool:
        return True

    @staticmethod
    def _build_mock_text(user_prompt: str) -> str:
        # Trích xuất tên lớp từ prompt nếu có để đảm bảo tính nhất quán với ResponseValidator
        pred_label = "negative"
        for cand in ("primary", "compensated", "negative"):
            if cand in user_prompt.lower():
                pred_label = cand
                break

        return (
            f"### Diễn giải lâm sàng (Mock Cloud LLM - 0 token)\n\n"
            f"- **Kết luận tham chiếu:** Hệ thống phân loại ghi nhận lớp `{pred_label}` "
            f"dựa trên bộ quy tắc C5.0 và đối chiếu mô hình Machine Learning.\n"
            f"- **Phân tích chỉ số:** Các chỉ số xét nghiệm (TSH, TT4, FTI, T3) đã được kiểm tra theo ngưỡng sinh lý.\n\n"
            f"> **Lưu ý y tế (Disclaimer):** Kết quả này chỉ phục vụ mục đích nghiên cứu và học tập, "
            f"không thay thế chẩn đoán lâm sàng của bác sĩ chuyên khoa."
        )

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = 768,
        temperature: float = 0.1,
    ) -> CloudResponse:
        content = self._build_mock_text(user_prompt)
        return CloudResponse(
            content=content,
            provider=self.provider,
            model=self.model,
            input_tokens=0,
            output_tokens=0,
            latency_ms=1.0,
            is_estimated_tokens=False,
        )

    def stream(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = 350,
        temperature: float = 0.1,
    ) -> Generator[dict[str, Any], None, None]:
        content = self._build_mock_text(user_prompt)
        for sentence in content.split("\n"):
            if sentence:
                yield {"type": "token", "text": sentence + "\n"}
        yield {"type": "usage", "input_tokens": 0, "output_tokens": 0, "is_estimated": False}
