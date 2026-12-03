"""CDSSService: Tầng điều phối trung tâm giữa RuleEngine, ML/TreeSHAP, RAG và ThyroidExplainer."""

from __future__ import annotations

import logging
from typing import Any, Generator, Mapping, Optional, Sequence

from backend.schemas import CDSSResponse, PatientInputRequest
from llm.explainer import ThyroidExplainer
from llm.schemas import ConsistencyInput, ExplanationResult
from machine_learning.inference import MLPrediction, ThyroidMLPredictor
from rag.knowledge_base import KnowledgeBase
from rule_based.rule_engine import RuleEngine, RulePrediction

logger = logging.getLogger(__name__)

_CLASS_DISPLAY_MAP = {
    "primary": "Suy giáp nguyên phát (Primary Hypothyroidism)",
    "compensated": "Suy giáp bù / cận lâm sàng (Compensated Hypothyroidism)",
    "negative": "Bình giáp / Không suy giáp (Euthyroid / Negative)",
    "secondary": "Suy giáp thứ phát (Secondary Hypothyroidism)",
}

_OUT_OF_SCOPE_NOTE = (
    "Bệnh lý suy giáp thứ phát / trung ương nằm ngoài phạm vi phân loại (Out-of-Scope) của mô hình 3 lớp Allhypo. "
    "Thuật toán C5.0 Rule #5 chỉ kiểm tra TSH <= 6.0 nên xếp ca bệnh vào nhóm negative; "
    "cơ chế Clinical Safety Override (DEC-004) ghi nhận nồng độ hormone giáp giảm bất thường "
    "(TT4 <= 61.0 nmol/L hoặc FTI <= 65.0) khi TSH không tăng để khuyến nghị đánh giá chuyên sâu trục tuyến yên - dưới đồi."
)


class CDSSService:
    """Service điều phối nghiệp vụ hỗ trợ quyết định lâm sàng bệnh lý tuyến giáp."""

    def __init__(
        self,
        rule_engine: Optional[RuleEngine] = None,
        knowledge_base: Optional[KnowledgeBase] = None,
        explainer: Optional[ThyroidExplainer] = None,
        ml_predictor: Optional[ThyroidMLPredictor] = None,
    ) -> None:
        self.rule_engine = rule_engine or RuleEngine()
        self.knowledge_base = knowledge_base or KnowledgeBase()
        try:
            self.knowledge_base.ensure_ready()
        except Exception as exc:
            logger.warning("Không thể khởi tạo dữ liệu RAG khi nạp CDSSService: %s", exc)

        if explainer is not None:
            self.explainer = explainer
            if self.explainer.knowledge_base is None:
                self.explainer.knowledge_base = self.knowledge_base
        else:
            self.explainer = ThyroidExplainer(knowledge_base=self.knowledge_base)

        if ml_predictor is not None:
            self.ml_predictor: Optional[ThyroidMLPredictor] = ml_predictor
        else:
            try:
                self.ml_predictor = ThyroidMLPredictor(
                    feature_set="TH2",
                    model_name="hist_gradient_boosting",
                )
            except FileNotFoundError as exc:
                logger.warning("Không tìm thấy artifact ML, chạy ở chế độ ML_NOT_READY: %s", exc)
                self.ml_predictor = None

    @staticmethod
    def _extract_request_params(
        request: PatientInputRequest | Mapping[str, Any],
    ) -> tuple[dict[str, Any], str, Optional[str], Optional[str]]:
        """Chuẩn hóa input dict, mode, provider, user_question và tự tính FTI nếu thiếu."""
        if isinstance(request, PatientInputRequest):
            features = request.to_features_dict()
            mode = request.explanation_mode
            provider = request.provider
            user_question = request.user_question
        else:
            features = dict(request)
            mode = str(features.get("explanation_mode", "auto"))
            provider_raw = features.get("provider")
            provider = str(provider_raw) if provider_raw is not None else None
            user_question = features.get("user_question")

        if features.get("FTI") is None:
            tt4 = features.get("TT4")
            t4u = features.get("T4U")
            if tt4 is not None and t4u is not None:
                try:
                    t4u_f = float(t4u)
                    if t4u_f > 0:
                        features["FTI"] = round(float(tt4) / t4u_f, 2)
                except (ValueError, TypeError):
                    pass

        return features, mode, provider, user_question

    def _run_rule_and_ml(
        self, features: Mapping[str, Any]
    ) -> tuple[RulePrediction, Optional[MLPrediction], ConsistencyInput]:
        """Thực thi Rule Engine C5.0, ML + TreeSHAP và đối chiếu tính nhất quán."""
        rule_pred: RulePrediction = self.rule_engine.predict(features)
        ml_pred: Optional[MLPrediction] = None

        if self.ml_predictor is not None:
            ml_pred = self.ml_predictor.predict(features)
            ml_conf = float(ml_pred.probabilities.get(ml_pred.predicted_class, 0.0))
            is_agreement = ml_pred.predicted_class == rule_pred.predicted_class
            consistency_status = "AGREEMENT" if is_agreement else "DISAGREEMENT"
            top_feats = tuple(
                (
                    str(item["feature"]),
                    float(item["signed_shap"])
                    if item.get("signed_shap") is not None
                    else float(item["importance"])
                    if item.get("importance") is not None
                    else 0.0,
                )
                for item in ml_pred.top_features
                if item.get("signed_shap") is not None or item.get("importance") is not None
            )
            consistency_input = ConsistencyInput(
                ml_predicted_class=ml_pred.predicted_class,
                ml_confidence=ml_conf,
                is_agreement=is_agreement,
                shap_top_features=top_feats,
                status=consistency_status,
                xai_method=getattr(ml_pred, "xai_method", "TreeSHAP"),
                expected_value=getattr(ml_pred, "expected_value", None),
            )
        else:
            consistency_input = ConsistencyInput(status="ML_NOT_READY")

        return rule_pred, ml_pred, consistency_input

    def _retrieve_rag_evidences(
        self,
        rule_pred: RulePrediction,
        user_question: Optional[str],
        top_k: int = 5,
    ) -> tuple[dict[str, Any], ...]:
        """Truy xuất top-k bằng chứng RAG phục vụ hiển thị trên giao diện."""
        try:
            rag_hits = self.knowledge_base.retrieve_evidence(
                query=user_question
                or f"Hypothyroidism {rule_pred.predicted_class} interpretation TSH FTI",
                rule_ids=list(rule_pred.triggered_rule_ids) or None,
                predicted_class=rule_pred.predicted_class,
                top_k=top_k,
            )
            return tuple(
                {
                    "chunk_id": h.chunk_id,
                    "score": h.score,
                    "source_document": str(h.metadata.get("source_document", "")),
                    "section": str(h.metadata.get("section", "")),
                    "content": h.content,
                    "citations": list(h.citations),
                }
                for h in rag_hits
            )
        except Exception as exc:
            logger.warning("Không thể truy xuất RAG evidences: %s", exc)
            return ()

    @staticmethod
    def _build_cdss_response(
        features: Mapping[str, Any],
        rule_pred: RulePrediction,
        ml_pred: Optional[MLPrediction],
        consistency_input: ConsistencyInput,
        explanation_res: ExplanationResult,
        rag_evidences: tuple[dict[str, Any], ...],
    ) -> CDSSResponse:
        citations_list = [
            {
                "title": c.source_title,
                "text": c.citation_text,
                "doi_or_url": c.doi_or_url,
                "section": c.section,
            }
            for c in explanation_res.citations
        ]

        val_report = explanation_res.validation_report
        is_secondary_alert = rule_pred.clinical_alert == "SUSPECT_SECONDARY_HYPOTHYROID"
        final_assessment = (
            "Nghi ngờ suy giáp trung ương — Cần đánh giá thêm"
            if is_secondary_alert
            else _CLASS_DISPLAY_MAP.get(rule_pred.predicted_class, rule_pred.predicted_class)
        )

        return CDSSResponse(
            predicted_class=rule_pred.predicted_class,
            class_display_name=_CLASS_DISPLAY_MAP.get(rule_pred.predicted_class, rule_pred.predicted_class),
            is_default=rule_pred.is_default,
            triggered_rule_ids=rule_pred.triggered_rule_ids,
            class_scores=rule_pred.class_scores,
            has_conflict=rule_pred.has_conflict,
            clinical_alert=rule_pred.clinical_alert,
            generation_mode=explanation_res.generation_mode,
            explanation_markdown=explanation_res.explanation_markdown,
            structured_sections=explanation_res.structured_sections,
            citations=tuple(citations_list),
            is_valid_validation=val_report.is_valid,
            validation_details=val_report.details,
            ml_predicted_class=ml_pred.predicted_class if ml_pred is not None else None,
            ml_probabilities=dict(ml_pred.probabilities) if ml_pred is not None else {},
            ml_model_name=f"{ml_pred.feature_set}:{ml_pred.model_name}" if ml_pred is not None else None,
            ml_top_features=list(ml_pred.top_features) if ml_pred is not None else [],
            ml_xai_method=getattr(ml_pred, "xai_method", "TreeSHAP") if ml_pred is not None else None,
            ml_explained_class=getattr(ml_pred, "explained_class", None) if ml_pred is not None else None,
            ml_expected_value=getattr(ml_pred, "expected_value", None) if ml_pred is not None else None,
            ml_decision_value=getattr(ml_pred, "decision_value", None) if ml_pred is not None else None,
            ml_additivity_residual=getattr(ml_pred, "additivity_residual", None) if ml_pred is not None else None,
            ml_is_additive=getattr(ml_pred, "is_additive", True) if ml_pred is not None else True,
            ml_xai_status=getattr(ml_pred, "xai_status", "UNAVAILABLE") if ml_pred is not None else "UNAVAILABLE",
            consistency_status=consistency_input.status,
            is_agreement=consistency_input.is_agreement,
            rag_evidences=rag_evidences,
            features_snapshot=dict(features),
            final_clinical_assessment=final_assessment,
            safety_override=is_secondary_alert,
            out_of_scope_note=_OUT_OF_SCOPE_NOTE if is_secondary_alert else None,
            status="SUCCESS",
            message="Phân tích lâm sàng và suy luận thành công.",
        )

    def predict_and_explain(
        self, request: PatientInputRequest | Mapping[str, Any]
    ) -> CDSSResponse:
        """Nhận dữ liệu ca bệnh, thực thi phân loại C5.0, ML/TreeSHAP, truy xuất RAG và sinh lời giải thích."""
        features, mode, provider, user_question = self._extract_request_params(request)
        rule_pred, ml_pred, consistency_input = self._run_rule_and_ml(features)
        rag_evidences = self._retrieve_rag_evidences(rule_pred, user_question, top_k=5)

        explanation_res = self.explainer.explain(
            patient_features=features,
            rule_prediction=rule_pred,
            consistency_result=consistency_input,
            user_question=user_question,
            override_mode=mode,
            provider=provider,
        )

        return self._build_cdss_response(
            features=features,
            rule_pred=rule_pred,
            ml_pred=ml_pred,
            consistency_input=consistency_input,
            explanation_res=explanation_res,
            rag_evidences=rag_evidences,
        )

    def predict_and_explain_stream(
        self, request: PatientInputRequest | Mapping[str, Any]
    ) -> tuple[CDSSResponse, Generator[str, None, None]]:
        """Thực thi phân loại C5.0, ML/TreeSHAP, RAG và trả về `(CDSSResponse, stream_generator)`."""
        features, mode, provider, user_question = self._extract_request_params(request)
        rule_pred, ml_pred, consistency_input = self._run_rule_and_ml(features)
        rag_evidences = self._retrieve_rag_evidences(rule_pred, user_question, top_k=5)

        explanation_res, stream_gen = self.explainer.explain_stream(
            patient_features=features,
            rule_prediction=rule_pred,
            consistency_result=consistency_input,
            user_question=user_question,
            override_mode=mode,
            provider=provider,
        )

        response = self._build_cdss_response(
            features=features,
            rule_pred=rule_pred,
            ml_pred=ml_pred,
            consistency_input=consistency_input,
            explanation_res=explanation_res,
            rag_evidences=rag_evidences,
        )
        return response, stream_gen

    def chat_stream(
        self,
        request: PatientInputRequest | Mapping[str, Any],
        user_question: str = "",
        chat_history: Sequence[Mapping[str, Any]] = (),
        explanation_mode: Optional[str] = None,
        provider: Optional[str] = None,
    ) -> tuple[ExplanationResult, Generator[str, None, None]]:
        """Hội thoại follow-up trực tiếp dựa trên ngữ cảnh ca bệnh và bằng chứng RAG."""
        features, req_mode, req_provider, req_question = self._extract_request_params(request)
        rule_pred, _, consistency_input = self._run_rule_and_ml(features)

        question = user_question or req_question or ""
        mode = explanation_mode or req_mode
        eff_provider = provider or req_provider

        return self.explainer.chat_stream(
            patient_features=features,
            rule_prediction=rule_pred,
            consistency_result=consistency_input,
            user_question=question,
            chat_history=chat_history,
            override_mode=mode,
            provider=eff_provider,
        )

    def analyze_patient(
        self, request: PatientInputRequest | Mapping[str, Any]
    ) -> CDSSResponse:
        """Bí danh tương thích cho `predict_and_explain`."""
        return self.predict_and_explain(request)

    def check_system_status(self) -> dict[str, Any]:
        """Kiểm tra tình trạng sẵn sàng của các thành phần trong hệ thống."""
        rule_ok = len(self.rule_engine.rules) == 9
        rag_count = self.knowledge_base.count()
        rag_ok = rag_count > 0

        gemini_ok = self.explainer._get_cloud_client("gemini").is_available()
        groq_ok = self.explainer._get_cloud_client("groq").is_available()
        active_provider = self.explainer.config.cloud_provider

        return {
            "rule_engine": {
                "status": "ONLINE" if rule_ok else "ERROR",
                "rules_loaded": len(self.rule_engine.rules),
                "default_class": self.rule_engine.default_class,
            },
            "rag_knowledge_base": {
                "status": "ONLINE" if rag_ok else "EMPTY",
                "chunks_count": rag_count,
                "collection": self.knowledge_base.vector_store.collection_name,
            },
            "cloud_llm": {
                "status": "ONLINE" if (gemini_ok or groq_ok) else "TEMPLATE_FALLBACK",
                "active_provider": active_provider,
                "mode": self.explainer.config.mode,
                "gemini_configured": gemini_ok,
                "groq_configured": groq_ok,
                "gemini_model": self.explainer.config.cloud_model_gemini,
                "groq_model": self.explainer.config.cloud_model_groq,
                "quota": self.explainer.quota_manager.get_status(),
            },
            "machine_learning": {
                "status": "ONLINE" if self.ml_predictor is not None else "OFFLINE",
                "model_name": self.ml_predictor.model_name if self.ml_predictor is not None else None,
                "feature_set": self.ml_predictor.feature_set if self.ml_predictor is not None else None,
            },
            "overall_status": "READY" if (rule_ok and rag_ok) else "DEGRADED",
        }
