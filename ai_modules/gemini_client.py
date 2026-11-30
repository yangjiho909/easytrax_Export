#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
🤖 Gemini 클라이언트 유틸
- google-generativeai 경량 래퍼
- 기본 모델: gemini-1.5-flash
"""

import os
import logging
from typing import Optional, Dict, Any, List

try:
    import google.generativeai as genai
    GEMINI_SDK_AVAILABLE = True
except Exception:
    GEMINI_SDK_AVAILABLE = False


logger = logging.getLogger(__name__)


class GeminiClient:
    """Gemini API 간단 래퍼"""

    def __init__(self,
                 api_key: Optional[str] = None,
                 model: str = "gemini-1.5-flash-8b",
                 temperature: float = 0.2,
                 top_k: Optional[int] = None,
                 top_p: Optional[float] = None,
                 max_output_tokens: int = 1024):
        if not GEMINI_SDK_AVAILABLE:
            raise ImportError("google-generativeai 패키지가 설치되지 않았습니다. requirements.txt를 확인하세요.")

        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY가 설정되지 않았습니다.")

        genai.configure(api_key=self.api_key)

        self.model_name = model
        self.generation_config: Dict[str, Any] = {
            "temperature": temperature,
            "max_output_tokens": max_output_tokens,
        }
        if top_k is not None:
            self.generation_config["top_k"] = top_k
        if top_p is not None:
            self.generation_config["top_p"] = top_p

        self._model = genai.GenerativeModel(model_name=self.model_name, generation_config=self.generation_config)
        logger.info(f"✅ Gemini 클라이언트 초기화: {self.model_name}")

    def generate(self, prompt: str, system_instruction: Optional[str] = None) -> str:
        """단일 프롬프트 텍스트 생성"""
        try:
            final_parts: List[Any] = []
            if system_instruction:
                final_parts.append(system_instruction)
            final_parts.append(prompt)

            resp = self._model.generate_content(final_parts)
            return (resp.text or "").strip()
        except Exception as e:
            logger.error(f"Gemini 생성 실패: {e}")
            raise

    def chat(self, messages: List[Dict[str, str]], system_instruction: Optional[str] = None) -> str:
        """대화형 생성. messages: [{role: user|model, content: str}]"""
        try:
            chat = self._model.start_chat(history=[])
            if system_instruction:
                # 시스템 지침을 첫 턴으로 주입
                chat.send_message(system_instruction)
            # 사용자/모델 메시지 순차 재현 후 마지막 user 기준 응답 생성
            last_user = None
            for m in messages:
                role = m.get("role", "user").lower()
                content = m.get("content", "")
                if role == "user":
                    last_user = content
                chat.send_message(content)
            if last_user is None:
                last_user = messages[-1]["content"] if messages else ""
            resp = chat.send_message(last_user)
            return (resp.text or "").strip()
        except Exception as e:
            logger.error(f"Gemini 채팅 실패: {e}")
            raise

    def analyze_image(self, image_data: bytes, prompt: str = "이 이미지를 분석해주세요.", mime_type: str = "image/jpeg") -> str:
        """
        멀티모달 이미지 분석 (Gemini Pro Vision)
        
        Args:
            image_data: 이미지 바이너리 데이터
            prompt: 분석 요청 프롬프트
            mime_type: 이미지 MIME 타입 (image/jpeg, image/png, etc.)
        
        Returns:
            str: 이미지 분석 결과
        """
        try:
            # Vision 모델로 전환 (2.5 Pro는 멀티모달 통합)
            vision_model = genai.GenerativeModel('gemini-1.5-flash-8b')
            
            # 이미지 파트 생성
            image_part = {
                "mime_type": mime_type,
                "data": image_data
            }
            
            # 멀티모달 콘텐츠 생성
            response = vision_model.generate_content([prompt, image_part])
            
            return (response.text or "").strip()
            
        except Exception as e:
            logger.error(f"Gemini Vision 분석 실패: {e}")
            # 백업: 기본 텍스트 응답
            return f"이미지 분석 중 오류가 발생했습니다: {str(e)}"

    def ocr_from_image(self, image_data: bytes, mime_type: str = "image/jpeg") -> str:
        """
        이미지에서 텍스트 추출 (OCR)
        
        Args:
            image_data: 이미지 바이너리 데이터
            mime_type: 이미지 MIME 타입
        
        Returns:
            str: 추출된 텍스트
        """
        ocr_prompt = """
        이 이미지에서 모든 텍스트를 정확히 추출해주세요. 
        다음 형식으로 응답해주세요:
        
        [추출된 텍스트]
        실제 텍스트 내용
        
        한국어, 영어, 숫자 모두 정확히 인식해주세요.
        """
        
        return self.analyze_image(image_data, ocr_prompt, mime_type)

    def analyze_document(self, image_data: bytes, document_type: str = "영양표시", mime_type: str = "image/jpeg") -> str:
        """
        문서 구조화된 분석
        
        Args:
            image_data: 문서 이미지 데이터
            document_type: 문서 타입 (영양표시, 상업송장, 포장명세서 등)
            mime_type: 이미지 MIME 타입
        
        Returns:
            str: 구조화된 분석 결과 (JSON 형식)
        """
        analysis_prompt = f"""
        이 {document_type} 이미지를 분석하여 다음 JSON 형식으로 응답해주세요:
        
        {{
            "document_type": "{document_type}",
            "extracted_fields": {{
                "key1": "value1",
                "key2": "value2"
            }},
            "raw_text": "추출된 전체 텍스트",
            "confidence": 0.95,
            "analysis_notes": ["분석 중 발견된 특이사항들"]
        }}
        
        정확성을 최우선으로 하고, 불확실한 정보는 null로 표시해주세요.
        """
        
        return self.analyze_image(image_data, analysis_prompt, mime_type)


