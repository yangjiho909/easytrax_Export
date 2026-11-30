#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
🤖 Gemini 2.5 Flash-Lite 기반 OCR 엔진
- Google Gemini 2.5 Flash-Lite API를 사용한 고성능 OCR
- 무료 할당량 활용으로 비용 최적화 (더 많은 무료 토큰)
- 한글, 영문, 중국어 등 다국어 지원
- 라벨 정보 자동 추출 및 구조화
- 향상된 정확도와 속도
"""

import os
import base64
import json
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime
import requests
from PIL import Image
import io

# 로깅 설정
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class GeminiOCREngine:
    """Gemini 2.5 Flash-Lite API를 사용한 OCR 엔진"""
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Gemini 2.5 Flash-Lite OCR 엔진 초기화
        
        Args:
            api_key: Gemini API 키 (환경변수 GEMINI_API_KEY에서 자동 로드)
        """
        self.api_key = api_key or os.getenv('GEMINI_API_KEY')
        if not self.api_key:
            logger.warning("Gemini API 키가 설정되지 않았습니다. 환경변수 GEMINI_API_KEY를 설정하세요.")
            self.available = False
        else:
            self.available = True
            
        self.base_url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash-8b:generateContent"
        self.headers = {
            "Content-Type": "application/json",
        }
        
        # 사용량 추적
        self.usage_tracker = {
            "requests_today": 0,
            "tokens_used_today": 0,
            "last_reset": datetime.now().date(),
            "daily_limit": 1500,  # Gemini 2.5 Flash-Lite 무료 일일 제한
            "rate_limit_per_minute": 15  # 분당 요청 제한
        }
        
        # OCR 패턴 정의
        self.extraction_patterns = {
            "product_name": [
                r"제품명[:\s]*([^\n\r]+)",
                r"Product[:\s]*([^\n\r]+)",
                r"상품명[:\s]*([^\n\r]+)",
                r"Item[:\s]*([^\n\r]+)"
            ],
            "manufacturer": [
                r"제조사[:\s]*([^\n\r]+)",
                r"제조원[:\s]*([^\n\r]+)",
                r"Manufacturer[:\s]*([^\n\r]+)",
                r"Made by[:\s]*([^\n\r]+)",
                r"Producer[:\s]*([^\n\r]+)"
            ],
            "ingredients": [
                r"원재료[:\s]*([^\n\r]+)",
                r"성분[:\s]*([^\n\r]+)",
                r"Ingredients[:\s]*([^\n\r]+)",
                r"Contents[:\s]*([^\n\r]+)"
            ],
            "net_weight": [
                r"순중량[:\s]*([^\n\r]+)",
                r"중량[:\s]*([^\n\r]+)",
                r"Net Weight[:\s]*([^\n\r]+)",
                r"Weight[:\s]*([^\n\r]+)"
            ],
            "expiry_date": [
                r"유통기한[:\s]*(\d{4}[-\/]\d{1,2}[-\/]\d{1,2})",
                r"사용기한[:\s]*(\d{4}[-\/]\d{1,2}[-\/]\d{1,2})",
                r"Expiry[:\s]*(\d{4}[-\/]\d{1,2}[-\/]\d{1,2})",
                r"Best before[:\s]*(\d{4}[-\/]\d{1,2}[-\/]\d{1,2})"
            ],
            "origin": [
                r"원산지[:\s]*([^\n\r]+)",
                r"원산국[:\s]*([^\n\r]+)",
                r"Origin[:\s]*([^\n\r]+)",
                r"Made in[:\s]*([^\n\r]+)"
            ]
        }
    
    def is_available(self) -> bool:
        """OCR 엔진 사용 가능 여부 확인"""
        return self.available and self.api_key is not None and self._check_rate_limit()
    
    def _check_rate_limit(self) -> bool:
        """API 사용량 제한 확인"""
        current_date = datetime.now().date()
        
        # 날짜가 바뀌면 사용량 초기화
        if self.usage_tracker["last_reset"] != current_date:
            self.usage_tracker["requests_today"] = 0
            self.usage_tracker["tokens_used_today"] = 0
            self.usage_tracker["last_reset"] = current_date
        
        # 일일 제한 확인
        if self.usage_tracker["requests_today"] >= self.usage_tracker["daily_limit"]:
            logger.warning(f"⚠️ Gemini API 일일 사용량 초과: {self.usage_tracker['requests_today']}/{self.usage_tracker['daily_limit']}")
            return False
        
        return True
    
    def _update_usage(self, tokens_used: int = 0):
        """사용량 업데이트"""
        self.usage_tracker["requests_today"] += 1
        self.usage_tracker["tokens_used_today"] += tokens_used
        
        logger.info(f"📊 Gemini API 사용량: {self.usage_tracker['requests_today']}/{self.usage_tracker['daily_limit']} 요청, {self.usage_tracker['tokens_used_today']} 토큰")
    
    def get_usage_stats(self) -> Dict:
        """사용량 통계 반환"""
        return {
            "requests_today": self.usage_tracker["requests_today"],
            "daily_limit": self.usage_tracker["daily_limit"],
            "remaining_requests": max(0, self.usage_tracker["daily_limit"] - self.usage_tracker["requests_today"]),
            "tokens_used_today": self.usage_tracker["tokens_used_today"],
            "last_reset": self.usage_tracker["last_reset"].isoformat()
        }
    
    def encode_image_to_base64(self, image_path: str) -> str:
        """
        이미지를 base64로 인코딩
        
        Args:
            image_path: 이미지 파일 경로
            
        Returns:
            base64 인코딩된 이미지 문자열
        """
        try:
            with open(image_path, "rb") as image_file:
                return base64.b64encode(image_file.read()).decode('utf-8')
        except Exception as e:
            logger.error(f"이미지 인코딩 실패: {e}")
            return ""
    
    def preprocess_image(self, image_path: str) -> str:
        """
        이미지 전처리 (크기 조정, 품질 개선)
        
        Args:
            image_path: 원본 이미지 경로
            
        Returns:
            전처리된 이미지의 base64 문자열
        """
        try:
            with Image.open(image_path) as img:
                # 이미지 크기 조정 (최대 2048px)
                max_size = 2048
                if img.width > max_size or img.height > max_size:
                    img.thumbnail((max_size, max_size), Image.Resampling.LANCZOS)
                
                # RGB 변환
                if img.mode != 'RGB':
                    img = img.convert('RGB')
                
                # 메모리에 저장
                buffer = io.BytesIO()
                img.save(buffer, format='JPEG', quality=85)
                buffer.seek(0)
                
                return base64.b64encode(buffer.getvalue()).decode('utf-8')
                
        except Exception as e:
            logger.error(f"이미지 전처리 실패: {e}")
            return self.encode_image_to_base64(image_path)
    
    def create_ocr_prompt(self, language: str = "korean") -> str:
        """
        OCR을 위한 프롬프트 생성
        
        Args:
            language: 언어 설정
            
        Returns:
            OCR 프롬프트 문자열
        """
        if language == "korean":
            return """이 이미지는 식품 라벨입니다. 다음 정보를 정확히 추출해주세요:

1. 제품명 (Product Name)
2. 제조사 (Manufacturer)
3. 원재료/성분 (Ingredients)
4. 순중량 (Net Weight)
5. 유통기한 (Expiry Date)
6. 원산지 (Origin)
7. 영양성분 정보 (Nutrition Information)
8. 알레르기 정보 (Allergen Information)

각 항목을 찾을 수 없으면 "정보 없음"으로 표시하고, JSON 형식으로 응답해주세요:

{
  "product_name": "추출된 제품명",
  "manufacturer": "추출된 제조사",
  "ingredients": "추출된 원재료",
  "net_weight": "추출된 중량",
  "expiry_date": "추출된 유통기한",
  "origin": "추출된 원산지",
  "nutrition_info": "추출된 영양성분",
  "allergen_info": "추출된 알레르기 정보"
}"""
        else:
            return """This is a food label image. Please extract the following information accurately:

1. Product Name
2. Manufacturer
3. Ingredients
4. Net Weight
5. Expiry Date
6. Origin
7. Nutrition Information
8. Allergen Information

If any item cannot be found, mark it as "No information" and respond in JSON format:

{
  "product_name": "extracted product name",
  "manufacturer": "extracted manufacturer",
  "ingredients": "extracted ingredients",
  "net_weight": "extracted weight",
  "expiry_date": "extracted expiry date",
  "origin": "extracted origin",
  "nutrition_info": "extracted nutrition info",
  "allergen_info": "extracted allergen info"
}"""
    
    def call_gemini_api(self, image_base64: str, prompt: str) -> Optional[Dict]:
        """
        Gemini API 호출
        
        Args:
            image_base64: base64 인코딩된 이미지
            prompt: OCR 프롬프트
            
        Returns:
            API 응답 데이터
        """
        try:
            payload = {
                "contents": [{
                    "parts": [
                        {"text": prompt},
                        {
                            "inline_data": {
                                "mime_type": "image/jpeg",
                                "data": image_base64
                            }
                        }
                    ]
                }],
                "generationConfig": {
                    "temperature": 0.1,
                    "topK": 32,
                    "topP": 1,
                    "maxOutputTokens": 2048,
                }
            }
            
            url = f"{self.base_url}?key={self.api_key}"
            response = requests.post(url, headers=self.headers, json=payload, timeout=30)
            
            # 사용량 업데이트
            self._update_usage()
            
            if response.status_code == 200:
                result = response.json()
                if 'candidates' in result and len(result['candidates']) > 0:
                    content = result['candidates'][0]['content']['parts'][0]['text']
                    return self.parse_ocr_response(content)
                else:
                    logger.error("Gemini API 응답에 내용이 없습니다.")
                    return None
            else:
                logger.error(f"Gemini API 호출 실패: {response.status_code} - {response.text}")
                return None
                
        except Exception as e:
            logger.error(f"Gemini API 호출 중 오류: {e}")
            return None
    
    def parse_ocr_response(self, response_text: str) -> Dict[str, Any]:
        """
        Gemini API 응답을 파싱하여 구조화된 데이터로 변환
        
        Args:
            response_text: API 응답 텍스트
            
        Returns:
            구조화된 OCR 결과
        """
        try:
            # JSON 부분만 추출
            start_idx = response_text.find('{')
            end_idx = response_text.rfind('}') + 1
            
            if start_idx != -1 and end_idx != -1:
                json_str = response_text[start_idx:end_idx]
                parsed_data = json.loads(json_str)
                
                # 데이터 정규화
                normalized_data = {}
                for key, value in parsed_data.items():
                    if isinstance(value, str) and value.strip():
                        normalized_data[key] = {
                            'value': value.strip(),
                            'confidence': 0.9,  # Gemini는 신뢰도 점수를 제공하지 않으므로 높은 값 설정
                            'source': 'gemini_ocr'
                        }
                    else:
                        normalized_data[key] = {
                            'value': '',
                            'confidence': 0.0,
                            'source': 'gemini_ocr'
                        }
                
                return normalized_data
            else:
                logger.warning("JSON 형식의 응답을 찾을 수 없습니다.")
                return self.create_empty_result()
                
        except json.JSONDecodeError as e:
            logger.error(f"JSON 파싱 실패: {e}")
            return self.create_empty_result()
        except Exception as e:
            logger.error(f"응답 파싱 중 오류: {e}")
            return self.create_empty_result()
    
    def create_empty_result(self) -> Dict[str, Any]:
        """빈 OCR 결과 생성"""
        return {
            'product_name': {'value': '', 'confidence': 0.0, 'source': 'gemini_ocr'},
            'manufacturer': {'value': '', 'confidence': 0.0, 'source': 'gemini_ocr'},
            'ingredients': {'value': '', 'confidence': 0.0, 'source': 'gemini_ocr'},
            'net_weight': {'value': '', 'confidence': 0.0, 'source': 'gemini_ocr'},
            'expiry_date': {'value': '', 'confidence': 0.0, 'source': 'gemini_ocr'},
            'origin': {'value': '', 'confidence': 0.0, 'source': 'gemini_ocr'},
            'nutrition_info': {'value': '', 'confidence': 0.0, 'source': 'gemini_ocr'},
            'allergen_info': {'value': '', 'confidence': 0.0, 'source': 'gemini_ocr'}
        }
    
    def extract_text_from_image(self, image_path: str, language: str = "korean") -> Dict[str, Any]:
        """
        이미지에서 텍스트 추출
        
        Args:
            image_path: 이미지 파일 경로
            language: 언어 설정
            
        Returns:
            추출된 텍스트 정보
        """
        if not self.available:
            logger.warning("Gemini OCR 엔진을 사용할 수 없습니다.")
            return self.create_empty_result()
        
        try:
            logger.info(f"Gemini OCR로 이미지 처리 시작: {image_path}")
            
            # 이미지 전처리
            image_base64 = self.preprocess_image(image_path)
            if not image_base64:
                logger.error("이미지 전처리 실패")
                return self.create_empty_result()
            
            # OCR 프롬프트 생성
            prompt = self.create_ocr_prompt(language)
            
            # Gemini API 호출
            result = self.call_gemini_api(image_base64, prompt)
            
            if result:
                logger.info("Gemini OCR 처리 완료")
                return result
            else:
                logger.warning("Gemini OCR 처리 실패")
                return self.create_empty_result()
                
        except Exception as e:
            logger.error(f"Gemini OCR 처리 중 오류: {e}")
            return self.create_empty_result()
    
    def get_usage_info(self) -> Dict[str, Any]:
        """사용량 정보 반환"""
        return {
            'engine': 'gemini_ocr',
            'available': self.available,
            'api_key_configured': bool(self.api_key),
            'features': [
                '다국어 OCR',
                '구조화된 데이터 추출',
                '이미지 전처리',
                '높은 정확도'
            ]
        }

# 테스트 함수
def test_gemini_ocr():
    """Gemini OCR 엔진 테스트"""
    engine = GeminiOCREngine()
    
    if not engine.is_available():
        print("❌ Gemini API 키가 설정되지 않았습니다.")
        print("환경변수 GEMINI_API_KEY를 설정하세요.")
        return
    
    print("✅ Gemini OCR 엔진 초기화 완료")
    print(f"사용량 정보: {engine.get_usage_info()}")
    
    # 테스트 이미지가 있다면 OCR 테스트
    test_image = "test_label.jpg"
    if os.path.exists(test_image):
        print(f"테스트 이미지로 OCR 실행: {test_image}")
        result = engine.extract_text_from_image(test_image)
        print(f"OCR 결과: {json.dumps(result, ensure_ascii=False, indent=2)}")
    else:
        print("테스트 이미지가 없습니다. test_label.jpg 파일을 추가하세요.")

if __name__ == "__main__":
    test_gemini_ocr()
