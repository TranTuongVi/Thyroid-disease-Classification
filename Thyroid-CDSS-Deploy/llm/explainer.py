"""ThyroidExplainer: Bộ điều phối trung tâm tầng sinh diễn giải lâm sàng.

Tích hợp Rule Engine, RAG Hybrid Search, ContextCompressor, ResponseCache,
QuotaManager, Cloud LLM Free Tier (Gemini / Groq / Mock), TemplateExplainer (0 token)
và ResponseValidator hậu kiểm an toàn y tế.
"""

from __future__ import annotations

import hashlib
import logging
import re
from typing import Any, Generator, Mapping, Optional

from llm.cloud_client import (
    BaseCloudClient,
    CloudAPIError,
    GeminiClient,
    GroqClient,
    MockCloudClient,
    RateLimitError,
)
from llm.config import LLMConfig
from llm.context_builder import ContextBuilder
from llm.context_compressor import ContextCompressor
from llm.prompt_templates import (
    FOLLOWUP_CHAT_SYSTEM_PROMPT,
    SYSTEM_PROMPT,
    build_followup_prompt,
    build_user_prompt,
)
from llm.quota_manager import QuotaManager
from llm.response_cache import ResponseCache
from llm.response_validator import ResponseValidator
from llm.schemas import (
    CitationSource,
    ConsistencyInput,
    ExplanationResult,
    PromptContext,
)
from llm.template_explainer import TemplateExplainer

logger = logging.getLogger(__name__)

_PROMPT_TEMPLATE_HASH = hashlib.sha256(SYSTEM_PROMPT.encode("utf-8")).hexdigest()[:16]


class ThyroidExplainer:
    """Orchestrator cung cấp API giải thích ca bệnh tuyến giáp hoàn chỉnh."""

    def __init__(
        self,
        config: Optional[LLMConfig] = None,
        knowledge_base: Optional[Any] = None,
        context_builder: Optional[ContextBuilder] = None,
        template_explainer: Optional[TemplateExplainer] = None,
        validator: Optional[ResponseValidator] = None,
        quota_manager: Optional[QuotaManager] = None,
        response_cache: Optional[ResponseCache] = None,
        context_compressor: Optional[ContextCompressor] = None,
        cloud_clients: Optional[dict[str, BaseCloudClient]] = None,
    ) -> None:
        self.config = config or LLMConfig.from_env()
        self.knowledge_base = knowledge_base
        self.context_builder = context_builder or ContextBuilder(default_top_k=self.config.rag_top_k)
        self.template_explainer = template_explainer or TemplateExplainer()
        self.validator = validator or ResponseValidator()
        self.quota_manager = quota_manager or QuotaManager(
            daily_token_budget=self.config.daily_token_budget
        )
        self.response_cache = response_cache or ResponseCache()
        self.context_compressor = context_compressor or ContextCompressor(
            max_rag_chunks=self.config.rag_top_k
        )
        self.cloud_clients: dict[str, BaseCloudClient] = cloud_clients or {
            "groq": GroqClient(
                api_key=self.config.groq_api_key,
                model=self.config.cloud_model_groq,
                timeout=self.config.request_timeout,
            ),
            "gemini": GeminiClient(
                api_key=self.config.gemini_api_key,
                model=self.config.cloud_model_gemini,
                timeout=self.config.request_timeout,
            ),
            "mock": MockCloudClient(),
        }

    def _get_cloud_client(self, provider: str) -> BaseCloudClient:
        if self.config.use_mock or provider == "mock":
            return self.cloud_clients.get("mock") or MockCloudClient()
        if provider in self.cloud_clients:
            return self.cloud_clients[provider]
        return MockCloudClient()

    @staticmethod
    def _compute_rag_hash(context: PromptContext) -> str:
        ids = "|".join(str(item.get("chunk_id", "")) for item in context.evidence_items)
        return hashlib.sha256(ids.encode("utf-8")).hexdigest()[:16]

    @staticmethod
    def _single_chunk_stream(result: ExplanationResult) -> tuple[ExplanationResult, Generator[str, None, None]]:
        def _gen() -> Generator[str, None, None]:
            yield result.explanation_markdown

        return result, _gen()

    def _resolve_cloud_target(
        self, mode: str, provider: Optional[str]
    ) -> Optional[str]:
        """Xác định cloud provider cần dùng, hoặc `None` nếu fallback về Template."""
        if mode == "template" or provider == "template":
            return None

        if provider in ("groq", "gemini", "mock"):
            return provider
        if mode in ("groq", "gemini", "mock"):
            return mode

        target_provider = self.config.cloud_provider
        if target_provider == "template":
            return None

        active_cloud = self._get_cloud_client(target_provider)
        if mode == "cloud" or (mode == "auto" and active_cloud.is_available()):
            return target_provider
        return None

    def explain(
        self,
        patient_features: Mapping[str, Any],
        rule_prediction: Any,
        consistency_result: Optional[ConsistencyInput] = None,
        user_question: Optional[str] = None,
        override_mode: Optional[str] = None,
        provider: Optional[str] = None,
    ) -> ExplanationResult:
        """Sinh văn bản giải thích hoàn chỉnh từ dữ liệu bệnh nhân và suy luận quy tắc."""
        mode = (override_mode or self.config.mode).lower()

        context = self.context_builder.build_context(
            patient_features=patient_features,
            rule_prediction=rule_prediction,
            knowledge_base=self.knowledge_base,
            consistency_result=consistency_result,
            user_question=user_question,
            top_k=self.config.rag_top_k,
        )

        target_provider = self._resolve_cloud_target(mode=mode, provider=provider)
        if target_provider is not None:
            return self._explain_with_cloud(
                patient_features=patient_features,
                context=context,
                provider=target_provider,
            )

        return self.template_explainer.explain(context)

    def _explain_with_cloud(
        self,
        patient_features: Mapping[str, Any],
        context: PromptContext,
        provider: str,
    ) -> ExplanationResult:
        compressed_ctx = self.context_compressor.compress_context(context)
        client = self._get_cloud_client(provider)

        cache_key = ResponseCache.compute_key(
            features=patient_features,
            model=f"{client.provider}:{client.model}",
            prompt_template_hash=_PROMPT_TEMPLATE_HASH,
            rag_hash=self._compute_rag_hash(compressed_ctx),
            user_question=compressed_ctx.user_question,
        )
        cached = self.response_cache.get(cache_key)
        if isinstance(cached, ExplanationResult):
            return cached

        if not client.is_available():
            return self._fallback_to_template(
                compressed_ctx,
                reason=f"Provider '{client.provider}' chưa cấu hình API key",
            )

        if client.provider != "mock" and not self.quota_manager.can_consume(
            estimated_tokens=self.config.max_output_tokens
        ):
            return self._fallback_to_template(
                compressed_ctx,
                reason="Đã hết ngân sách token trong ngày (QuotaManager)",
            )

        try:
            user_prompt = build_user_prompt(compressed_ctx)
            resp = client.generate(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=user_prompt,
                max_tokens=self.config.max_output_tokens,
                temperature=self.config.temperature,
            )
            if client.provider != "mock":
                self.quota_manager.record_usage(
                    provider=resp.provider,
                    model=resp.model,
                    input_tokens=resp.input_tokens,
                    output_tokens=resp.output_tokens,
                )

            cleaned_text = re.sub(
                r"(?:\[\d+\][\s,]*){3,}(?:\[\d+)?",
                "(Xem chi tiết các tài liệu trích dẫn y khoa tại Tab 'Bằng chứng y văn (RAG)')",
                resp.content,
            )
            if not self.validator._check_disclaimer(cleaned_text):
                cleaned_text += (
                    "\n\n> **Lưu ý:** Hệ thống hỗ trợ quyết định lâm sàng phục vụ mục đích nghiên cứu "
                    "và học tập, không thay thế chẩn đoán hoặc chỉ định của bác sĩ chuyên khoa."
                )
            report = self.validator.validate(cleaned_text, compressed_ctx)
            if not report.is_valid:
                return self._fallback_to_template(
                    compressed_ctx,
                    reason=f"Đầu ra Cloud LLM không vượt qua kiểm định y tế: {'; '.join(report.details)}",
                )

            citations = self._extract_citations_from_context(compressed_ctx)
            result = ExplanationResult(
                predicted_class=compressed_ctx.rule_prediction.get("predicted_class", "negative"),
                generation_mode=f"cloud:{resp.provider}",
                explanation_markdown=cleaned_text,
                structured_sections={"content": cleaned_text},
                citations=tuple(citations),
                validation_report=report,
                clinical_alert=compressed_ctx.rule_prediction.get("clinical_alert"),
                is_disclaimer_included=self.validator._check_disclaimer(cleaned_text),
            )
            self.response_cache.set(cache_key, result)
            return result
        except (RateLimitError, CloudAPIError, Exception) as exc:
            logger.warning("Cloud LLM (%s) gặp lỗi, chuyển fallback Template: %s", provider, exc)
            return self._fallback_to_template(compressed_ctx, reason=str(exc))

    def explain_stream(
        self,
        patient_features: Mapping[str, Any],
        rule_prediction: Any,
        consistency_result: Optional[ConsistencyInput] = None,
        user_question: Optional[str] = None,
        override_mode: Optional[str] = None,
        provider: Optional[str] = None,
    ) -> tuple[ExplanationResult, Generator[str, None, None]]:
        """Sinh văn bản giải thích dạng streaming từng token (Cloud LLM) hoặc Template tức thì."""
        mode = (override_mode or self.config.mode).lower()

        context = self.context_builder.build_context(
            patient_features=patient_features,
            rule_prediction=rule_prediction,
            knowledge_base=self.knowledge_base,
            consistency_result=consistency_result,
            user_question=user_question,
            top_k=self.config.rag_top_k,
        )

        target_provider = self._resolve_cloud_target(mode=mode, provider=provider)
        if target_provider is not None:
            return self._stream_cloud(patient_features, context, target_provider)

        template_res = self.template_explainer.explain(context)
        return self._single_chunk_stream(template_res)

    def _stream_cloud(
        self,
        patient_features: Mapping[str, Any],
        context: PromptContext,
        provider: str,
    ) -> tuple[ExplanationResult, Generator[str, None, None]]:
        compressed_ctx = self.context_compressor.compress_context(context)
        client = self._get_cloud_client(provider)

        if not client.is_available():
            fb = self._fallback_to_template(
                compressed_ctx,
                reason=f"Provider '{client.provider}' chưa cấu hình API key",
            )
            return self._single_chunk_stream(fb)

        if client.provider != "mock" and not self.quota_manager.can_consume(
            estimated_tokens=self.config.max_output_tokens
        ):
            fb = self._fallback_to_template(
                compressed_ctx,
                reason="Đã hết ngân sách token trong ngày (QuotaManager)",
            )
            return self._single_chunk_stream(fb)

        pred_class = compressed_ctx.rule_prediction.get("predicted_class", "negative")
        alert = compressed_ctx.rule_prediction.get("clinical_alert")
        citations = self._extract_citations_from_context(compressed_ctx)

        initial_res = ExplanationResult(
            predicted_class=pred_class,
            generation_mode=f"cloud:{client.provider}",
            explanation_markdown="",
            structured_sections={},
            citations=tuple(citations),
            validation_report=self.validator.validate("Tuyên bố miễn trừ trách nhiệm y tế.", compressed_ctx),
            clinical_alert=alert,
            is_disclaimer_included=True,
        )

        user_prompt = build_user_prompt(compressed_ctx)

        def _gen_cloud() -> Generator[str, None, None]:
            try:
                for event in client.stream(
                    system_prompt=SYSTEM_PROMPT,
                    user_prompt=user_prompt,
                    max_tokens=self.config.max_output_tokens,
                    temperature=self.config.temperature,
                ):
                    if event.get("type") == "token":
                        yield str(event.get("text", ""))
                    elif event.get("type") == "usage" and client.provider != "mock":
                        self.quota_manager.record_usage(
                            provider=client.provider,
                            model=client.model,
                            input_tokens=int(event.get("input_tokens", 0)),
                            output_tokens=int(event.get("output_tokens", 0)),
                        )
            except (RateLimitError, CloudAPIError, Exception) as exc:
                logger.warning("Cloud stream (%s) lỗi, fallback Template: %s", provider, exc)
                fb = self._fallback_to_template(compressed_ctx, reason=str(exc))
                yield "\n\n" + fb.explanation_markdown

        return initial_res, _gen_cloud()

    def _fallback_to_template(self, context: PromptContext, reason: str) -> ExplanationResult:
        """Kích hoạt chốt an toàn fallback sang TemplateExplainer tất định."""
        template_res = self.template_explainer.explain(context)
        new_report = self.validator.validate(template_res.explanation_markdown, context)

        fallback_notice = (
            f"> [!NOTE]\n"
            f"> **Chuyển chế độ an toàn (Safe Fallback):** Hệ thống tự động chuyển sang chế độ mẫu chuẩn tất định "
            f"(TemplateExplainer) do: *{reason}*.\n\n"
        )
        return ExplanationResult(
            predicted_class=template_res.predicted_class,
            generation_mode="template_fallback",
            explanation_markdown=fallback_notice + template_res.explanation_markdown,
            structured_sections=template_res.structured_sections,
            citations=template_res.citations,
            validation_report=new_report,
            clinical_alert=template_res.clinical_alert,
            is_disclaimer_included=template_res.is_disclaimer_included,
        )

    @staticmethod
    def _extract_citations_from_context(context: PromptContext) -> list[CitationSource]:
        sources: list[CitationSource] = []
        for item in context.evidence_items:
            src = item.get("source_file", "")
            sec = item.get("section", "")
            content = item.get("content", "")
            cits = item.get("citations", [])
            doi = cits[0] if cits else None
            sources.append(
                CitationSource(
                    source_title=f"{src} - {sec}",
                    citation_text=content[:200] + "..." if len(content) > 200 else content,
                    doi_or_url=doi,
                    section=sec,
                )
            )
        return sources

    def chat_stream(
        self,
        patient_features: Mapping[str, Any],
        rule_prediction: Any,
        consistency_result: Optional[ConsistencyInput] = None,
        user_question: str = "",
        chat_history: Any = (),
        override_mode: Optional[str] = None,
        provider: Optional[str] = None,
    ) -> tuple[ExplanationResult, Generator[str, None, None]]:
        """Sinh câu trả lời hội thoại tiếp nối (Follow-up) trực tiếp, không sinh lại báo cáo 5 phần."""
        mode = (override_mode or self.config.mode).lower()

        context = self.context_builder.build_context(
            patient_features=patient_features,
            rule_prediction=rule_prediction,
            knowledge_base=self.knowledge_base,
            consistency_result=consistency_result,
            user_question=user_question,
            top_k=self.config.rag_top_k,
        )

        compressed_ctx = self.context_compressor.compress_context(context)
        citations = self._extract_citations_from_context(compressed_ctx)
        pred_class = compressed_ctx.rule_prediction.get("predicted_class", "negative")
        alert = compressed_ctx.rule_prediction.get("clinical_alert")

        eff_provider = provider or (
            mode if mode in ("groq", "gemini", "mock") else self.config.cloud_provider
        )

        initial_res = ExplanationResult(
            predicted_class=pred_class,
            generation_mode=f"chat:{eff_provider}",
            explanation_markdown="",
            structured_sections={},
            citations=tuple(citations),
            validation_report=self.validator.validate("Tuyên bố miễn trừ trách nhiệm y tế.", compressed_ctx),
            clinical_alert=alert,
            is_disclaimer_included=True,
        )

        client = self._get_cloud_client(eff_provider)
        if not client.is_available() or mode == "template" or provider == "template":
            def _gen_fallback() -> Generator[str, None, None]:
                yield (
                    f"Dựa trên các chỉ số của bệnh nhân (TSH={patient_features.get('TSH')}, "
                    f"TT4={patient_features.get('TT4')}), ca bệnh được đánh giá thuộc nhóm {pred_class}. "
                    f"Đối với câu hỏi \"{user_question}\": Vui lòng tham khảo ý kiến chuyên gia nội tiết "
                    f"để được tư vấn chuyên sâu."
                )

            return initial_res, _gen_fallback()

        followup_user_prompt = build_followup_prompt(
            context=compressed_ctx,
            user_question=user_question,
            chat_history=chat_history,
        )

        def _gen_chat_stream() -> Generator[str, None, None]:
            try:
                for event in client.stream(
                    system_prompt=FOLLOWUP_CHAT_SYSTEM_PROMPT,
                    user_prompt=followup_user_prompt,
                    max_tokens=self.config.max_output_tokens,
                    temperature=self.config.temperature,
                ):
                    if event.get("type") == "token":
                        yield str(event.get("text", ""))
                    elif event.get("type") == "usage" and client.provider != "mock":
                        self.quota_manager.record_usage(
                            provider=client.provider,
                            model=client.model,
                            input_tokens=int(event.get("input_tokens", 0)),
                            output_tokens=int(event.get("output_tokens", 0)),
                        )
            except Exception as exc:
                logger.warning("Lỗi khi stream Follow-up Chat: %s", exc)
                yield f"\n\n*Ghi chú:* Đã xảy ra gián đoạn khi kết nối phản hồi: {exc}"

        return initial_res, _gen_chat_stream()
