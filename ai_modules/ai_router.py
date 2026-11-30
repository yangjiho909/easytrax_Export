#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
🧭 AI 라우터
- 우선순위: Gemini 1.5 Flash → FreeAIIntegration(기존 무료 경로)
- 용도: AI 어시스턴트 탭 전용 호출 진입점
"""

import os
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)


class AIAssistantRouter:
    """AI 어시스턴트용 라우터"""

    def __init__(self):
        self.use_gemini = bool(os.getenv("GEMINI_API_KEY"))
        self.gemini_client = None
        if self.use_gemini:
            try:
                from .gemini_client import GeminiClient
                self.gemini_client = GeminiClient()
                logger.info("✅ AIAssistantRouter: Gemini 활성화")
            except Exception as e:
                logger.warning(f"Gemini 초기화 실패, 폴백 사용: {e}")
                self.use_gemini = False

        # 폴백 통합 엔진
        try:
            from free_ai_api_integration import FreeAIIntegration
            self.free_ai = FreeAIIntegration()
        except Exception as e:
            logger.warning(f"FreeAIIntegration 초기화 실패: {e}")
            self.free_ai = None

    def answer(self, query: str, tab_type: str) -> Dict[str, Any]:
        """질문에 대한 답변 생성 (간단 포맷)"""
        system_prompt = self._build_system_prompt(tab_type)

        # 1) Gemini 시도
        if self.use_gemini and self.gemini_client:
            try:
                text = self.gemini_client.generate(query, system_instruction=system_prompt)
                return {
                    "answer": text,
                    "confidence_score": 0.7,
                    "sources": [],
                    "tab_type": tab_type,
                    "provider": "gemini"
                }
            except Exception as e:
                logger.warning(f"Gemini 응답 실패, 폴백 시도: {e}")

        # 2) 폴백: FreeAIIntegration 간단 요약
        if self.free_ai:
            try:
                # FreeAIIntegration은 통관사례 중심이라 간단 요약 생성으로 변환
                fake_cases = []
                fake_product = {"name": "", "hs_code": "", "export_country": "", "import_country": ""}
                result = self.free_ai.analyze_customs_risk_with_ai(query, fake_cases, fake_product)
                return {
                    "answer": result.summary,
                    "confidence_score": result.confidence / 1.0,
                    "sources": [],
                    "tab_type": tab_type,
                    "provider": result.source
                }
            except Exception as e:
                logger.error(f"폴백 엔진 실패: {e}")

        # 3) 최종 폴백: 고정 문구
        return {
            "answer": "지금은 AI 연결이 원활하지 않습니다. 잠시 후 다시 시도해주세요.",
            "confidence_score": 0.2,
            "sources": [],
            "tab_type": tab_type,
            "provider": "fallback"
        }

    def _build_system_prompt(self, tab_type: str) -> str:
        if tab_type == "customs":
            return (
                "당신은 수출 통관 거부사례 분석 어시스턴트입니다. 한국어로 짧고 명확하게 답하세요. "
                "사실 기반, 단계적 요약, 불확실하면 근거 부족을 명시하세요."
            )
        else:
            return (
                "당신은 수출 규제정보 요약 어시스턴트입니다. 한국어로 핵심만 간결히 정리하세요. "
                "필요서류/주의사항/핵심 기준을 목록 형태로 요약하세요."
            )


