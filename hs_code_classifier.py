#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
🏷️ HS 코드 자동 분류 시스템
- OCR 처리된 텍스트에서 HS 코드 자동 분류
- 데모를 위한 하드코딩된 분류 데이터 포함
- 다국어 지원 (한국어, 영어, 중국어)
"""

import os
import re
import json
import logging
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass
from datetime import datetime
import pandas as pd
from hs_rule_engine import KCSRuleEngine

@dataclass
class HSClassificationResult:
    """HS 코드 분류 결과"""
    hs_code: str
    description: str
    confidence: float
    category: str
    subcategory: str
    requirements: List[str]
    restrictions: List[str]
    source: str
    timestamp: datetime

class HSClassifier:
    """HS 코드 자동 분류기"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        
        # HS 코드 데이터베이스 (하드코딩된 데모 데이터)
        self.hs_database = self._load_hs_database()
        
        # 키워드 매칭 규칙
        self.keyword_rules = self._load_keyword_rules()
        
        # 제품 카테고리 매핑
        self.product_categories = self._load_product_categories()

        # 관세청 TSV 기반 규칙 엔진
        kcs_tsv_path = os.path.join(os.path.dirname(__file__), 'hs_code_data', '관세청_HS부호_20250101.xlsx - 2025.1.1..tsv')
        self.kcs_engine = KCSRuleEngine(kcs_tsv_path)
        try:
            self.kcs_engine.load()
            self.logger.info("📚 KCS 규칙 엔진 로드 완료")
        except Exception as e:
            self.logger.warning(f"KCS 규칙 엔진 로드 실패: {e}")
    
    def _load_hs_database(self) -> Dict[str, Dict]:
        """HS 코드 데이터베이스 로드 (하드코딩된 데모 데이터)"""
        return {
            "1902.30": {
                "description": "면류(라면, 스파게티 등)",
                "category": "면류",
                "subcategory": "건면류",
                "requirements": ["성분표", "영양성분표", "유통기한", "원산지표시"],
                "restrictions": ["식품첨가물 기준 준수", "미생물 기준 준수"],
                "duty_rate": {"중국": 15.0, "미국": 2.4, "한국": 0.0}
            },
            "1902.11": {
                "description": "면류(생면)",
                "category": "면류", 
                "subcategory": "생면류",
                "requirements": ["성분표", "영양성분표", "유통기한", "원산지표시", "보관온도"],
                "restrictions": ["식품첨가물 기준 준수", "미생물 기준 준수", "냉장보관"],
                "duty_rate": {"중국": 20.0, "미국": 3.2, "한국": 0.0}
            },
            "2106.90": {
                "description": "식품첨가물",
                "category": "식품첨가물",
                "subcategory": "기타",
                "requirements": ["성분표", "사용량", "원산지표시"],
                "restrictions": ["식약처 승인", "사용기준 준수"],
                "duty_rate": {"중국": 10.0, "미국": 1.8, "한국": 0.0}
            },
            "4811.41": {
                "description": "식품포장지",
                "category": "포장재",
                "subcategory": "식품용",
                "requirements": ["재질표시", "식품접촉용", "원산지표시"],
                "restrictions": ["식품안전기준 준수", "유해물질 함유금지"],
                "duty_rate": {"중국": 8.0, "미국": 1.5, "한국": 0.0}
            },
            "1806.20": {
                "description": "초콜릿 제품",
                "category": "과자류",
                "subcategory": "초콜릿",
                "requirements": ["성분표", "영양성분표", "유통기한", "원산지표시"],
                "restrictions": ["식품첨가물 기준 준수", "미생물 기준 준수"],
                "duty_rate": {"중국": 18.0, "미국": 3.2, "한국": 0.0}
            },
            "1905.31": {
                "description": "쿠키 및 비스킷",
                "category": "과자류",
                "subcategory": "구운과자",
                "requirements": ["성분표", "영양성분표", "유통기한", "원산지표시"],
                "restrictions": ["식품첨가물 기준 준수", "미생물 기준 준수"],
                "duty_rate": {"중국": 20.0, "미국": 2.8, "한국": 0.0}
            },
            "1905.90": {
                "description": "기타 빵류 및 과자류",
                "category": "과자류",
                "subcategory": "기타과자",
                "requirements": ["성분표", "영양성분표", "유통기한", "원산지표시"],
                "restrictions": ["식품첨가물 기준 준수", "미생물 기준 준수"],
                "duty_rate": {"중국": 20.0, "미국": 2.8, "한국": 0.0}
            }
        }
    
    def _load_keyword_rules(self) -> Dict[str, List[str]]:
        """키워드 매칭 규칙 로드"""
        return {
            "면류": ["라면", "스파게티", "파스타", "우동", "소바", "국수", "면", "noodle", "ramen", "pasta"],
            "건면류": ["건면", "드라이면", "인스턴트", "즉석", "instant", "dry", "dehydrated"],
            "생면류": ["생면", "신선면", "냉면", "fresh", "raw", "cold"],
            "식품첨가물": ["첨가물", "보존료", "색소", "향료", "additive", "preservative", "color", "flavor"],
            "포장재": ["포장", "포장지", "봉투", "박스", "packaging", "wrapper", "box", "bag"],
            "과자류": ["초콜릿", "쿠키", "비스킷", "과자", "빵", "케이크", "chocolate", "cookie", "biscuit", "cake", "snack"],
            "초콜릿": ["초콜릿", "코코아", "chocolate", "cocoa", "dark", "milk"],
            "구운과자": ["쿠키", "비스킷", "cookie", "biscuit", "크래커", "cracker"],
            "기타과자": ["과자", "스낵", "snack", "빵", "bread", "케이크", "cake"]
        }
    
    def _load_product_categories(self) -> Dict[str, str]:
        """제품 카테고리 매핑"""
        return {
            "라면": "면류",
            "스파게티": "면류", 
            "파스타": "면류",
            "우동": "면류",
            "소바": "면류",
            "국수": "면류",
            "면": "면류",
            "첨가물": "식품첨가물",
            "보존료": "식품첨가물",
            "색소": "식품첨가물",
            "향료": "식품첨가물",
            "포장지": "포장재",
            "봉투": "포장재",
            "박스": "포장재",
            "초콜릿": "과자류",
            "쿠키": "과자류",
            "비스킷": "과자류",
            "과자": "과자류",
            "빵": "과자류",
            "케이크": "과자류",
            "chocolate": "과자류",
            "cookie": "과자류",
            "biscuit": "과자류",
            "cake": "과자류"
        }
    
    def classify_from_ocr_text(self, ocr_text: str, language: str = "ko") -> List[HSClassificationResult]:
        """OCR 처리된 텍스트에서 HS 코드 분류"""
        self.logger.info(f"🔍 HS 코드 분류 시작: {language}")
        
        try:
            # 텍스트 전처리
            processed_text = self._preprocess_text(ocr_text, language)
            
            # 제품명 추출
            product_names = self._extract_product_names(processed_text, language)
            
            # HS 코드 분류
            results = []
            for product_name in product_names:
                classification = self._classify_product(product_name, processed_text)
                if classification:
                    results.append(classification)
            
            # 신뢰도 순으로 정렬
            results.sort(key=lambda x: x.confidence, reverse=True)
            
            self.logger.info(f"✅ HS 코드 분류 완료: {len(results)}개 결과")
            return results
            
        except Exception as e:
            self.logger.error(f"❌ HS 코드 분류 실패: {e}")
            return []
    
    def _preprocess_text(self, text: str, language: str) -> str:
        """텍스트 전처리"""
        # 소문자 변환 (영어)
        if language in ["en", "english"]:
            text = text.lower()
        
        # 특수문자 제거
        text = re.sub(r'[^\w\s가-힣]', ' ', text)
        
        # 공백 정리
        text = re.sub(r'\s+', ' ', text).strip()
        
        return text
    
    def _extract_product_names(self, text: str, language: str) -> List[str]:
        """제품명 추출"""
        products = []
        
        # 언어별 제품명 패턴
        if language in ["ko", "korean"]:
            # 한국어 패턴
            patterns = [
                r'제품명[:\s]*([^\n]+)',
                r'상품명[:\s]*([^\n]+)',
                r'라면[^\s]*',
                r'면류[^\s]*',
                r'파스타[^\s]*',
                r'스파게티[^\s]*'
            ]
        elif language in ["zh", "chinese"]:
            # 중국어 패턴
            patterns = [
                r'产品名[:\s]*([^\n]+)',
                r'商品名[:\s]*([^\n]+)',
                r'面条[^\s]*',
                r'拉面[^\s]*',
                r'意大利面[^\s]*'
            ]
        else:
            # 영어 패턴
            patterns = [
                r'product[:\s]*([^\n]+)',
                r'item[:\s]*([^\n]+)',
                r'noodle[^\s]*',
                r'ramen[^\s]*',
                r'pasta[^\s]*',
                r'spaghetti[^\s]*'
            ]
        
        for pattern in patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            products.extend(matches)
        
        # 중복 제거 및 정리
        products = list(set([p.strip() for p in products if p.strip()]))
        
        return products
    
    def _classify_product(self, product_name: str, full_text: str) -> Optional[HSClassificationResult]:
        """개별 제품 분류"""
        # 카테고리 매칭
        category = self._match_category(product_name)
        if not category:
            return None
        
        # HS 코드 매칭 (기존 규칙 + KCS 스코어 융합)
        hs_code = self._match_hs_code(category, product_name, full_text)
        if not hs_code:
            return None
        
        # 신뢰도 계산
        confidence = self._calculate_confidence(product_name, category, hs_code, full_text)
        
        # 결과 생성
        hs_info = self.hs_database[hs_code]
        
        return HSClassificationResult(
            hs_code=hs_code,
            description=hs_info["description"],
            confidence=confidence,
            category=hs_info["category"],
            subcategory=hs_info["subcategory"],
            requirements=hs_info["requirements"],
            restrictions=hs_info["restrictions"],
            source="AI 분류",
            timestamp=datetime.now()
        )
    
    def _match_category(self, product_name: str) -> Optional[str]:
        """제품 카테고리 매칭"""
        for keyword, category in self.product_categories.items():
            if keyword.lower() in product_name.lower():
                return category
        return None
    
    def _match_hs_code(self, category: str, product_name: str, full_text: str) -> Optional[str]:
        """HS 코드 매칭: 기존 키워드 스코어 + 관세청 데이터 기반 스코어 + 속성 스코어 융합"""
        base_candidates: List[Tuple[str, float]] = []
        for hs_code, info in self.hs_database.items():
            if info["category"] == category:
                base_score = self._calculate_keyword_score(product_name, full_text, info)
                base_candidates.append((hs_code, base_score))

        if not base_candidates:
            return None

        # 관세청 스코어
        kcs_scores: Dict[str, float] = self.kcs_engine.score(product_name, full_text) if getattr(self, 'kcs_engine', None) else {}

        # 속성 스코어 산출: 재질/용도/가공/성분비율 등의 신호 추출
        attr_scores: Dict[str, float] = self._attribute_score_map(full_text)

        # 융합: normalized 가중합 (초기값)
        # base_score 0.4, kcs_score 0.4, attr_score 0.2
        fused: List[Tuple[str, float]] = []
        # kcs가 10자리 코드(HS부호)일 수 있어 앞 4~6자리로도 매핑 가능(간단히 prefix 매칭)
        def best_kcs_for(code: str) -> float:
            if not kcs_scores:
                return 0.0
            prefixes = {code[:4], code[:6], code.replace('.', '')[:4], code.replace('.', '')[:6]}
            best = 0.0
            for k, v in kcs_scores.items():
                if any(str(k).startswith(p) for p in prefixes if p):
                    if v > best:
                        best = v
            return best

        # 정규화용 최대값
        max_base = max(s for _, s in base_candidates) or 1.0
        for code, base in base_candidates:
            kcs = best_kcs_for(code)
            attr = attr_scores.get(code, 0.0)
            fused_score = 0.4 * (base / max_base) + 0.4 * kcs + 0.2 * attr
            fused.append((code, fused_score))

        fused.sort(key=lambda x: x[1], reverse=True)
        return fused[0][0]

    def _attribute_score_map(self, full_text: str) -> Dict[str, float]:
        """속성 기반 스코어: 설명-코드 규칙과 키워드로 단순 점수화"""
        text = full_text.lower()
        scores: Dict[str, float] = {}
        # 예시 규칙: 플라스틱 용기 → 3923 계열 가산
        if any(k in text for k in ["플라스틱 용기", "plastic container", "플라스틱 저장", "용기"]):
            # 3923.x 프리픽스 우대
            scores["3923.00"] = 1.0
        # 면류 + 건조/즉석 신호 → 1902.x 가산
        if any(k in text for k in ["라면", "면류", "noodle", "ramen", "pasta"]) and any(k in text for k in ["건조", "즉석", "instant", "dry", "dehydrated"]):
            scores["1902.30"] = max(scores.get("1902.30", 0.0), 1.0)
        # 성분비율 신호: 밀가루 비율이 높으면 1902 우대
        if any(k in text for k in ["밀가루", "wheat"]) and any(sym in text for sym in ["%", "percent"]):
            scores["1902.30"] = max(scores.get("1902.30", 0.0), 0.6)
        return scores

    def explain(self, product_name: str, full_text: str, hs_code: str) -> Dict[str, Any]:
        """분류 근거 요약: 적용 규칙/키워드/KCS 매칭 근거 반환"""
        explanation: Dict[str, Any] = {
            'rules': [],
            'kcs_matches': [],
            'keywords': []
        }
        text = f"{product_name} {full_text}".strip().lower()

        # 규칙 근거
        if any(k in text for k in ["플라스틱 용기", "plastic container", "플라스틱 저장", "용기"]):
            explanation['rules'].append("플라스틱 용기 규칙 적용(3923 우대)")
        if any(k in text for k in ["라면", "면류", "noodle", "ramen", "pasta"]) and any(k in text for k in ["건조", "즉석", "instant", "dry", "dehydrated"]):
            explanation['rules'].append("면류+건조 신호(1902 가산)")
        if any(k in text for k in ["밀가루", "wheat"]) and any(sym in text for sym in ["%", "percent"]):
            explanation['rules'].append("성분비율: 밀가루 비율 신호")

        # 키워드 근거 (카테고리/서브카테고리)
        hs_info = self.hs_database.get(hs_code, {})
        cat_keywords = self.keyword_rules.get(hs_info.get('category', ''), [])
        sub_keywords = self.keyword_rules.get(hs_info.get('subcategory', ''), [])
        hit_keywords = []
        for kw in set(cat_keywords + sub_keywords):
            if kw.lower() in text:
                hit_keywords.append(kw)
        explanation['keywords'] = hit_keywords[:10]

        # KCS 근거 (prefix 매칭)
        try:
            kcs_scores = self.kcs_engine.score(product_name, full_text) if getattr(self, 'kcs_engine', None) else {}
            digits = hs_code.replace('.', '')
            prefixes = {digits[:4], digits[:6]}
            matches = []
            for k, v in kcs_scores.items():
                k_str = str(k)
                if any(k_str.startswith(p) for p in prefixes if p):
                    matches.append({'hs_prefix': k_str[:6], 'score': round(float(v), 3)})
            matches.sort(key=lambda x: x['score'], reverse=True)
            explanation['kcs_matches'] = matches[:5]
        except Exception:
            pass

        return explanation
    
    def _calculate_keyword_score(self, product_name: str, full_text: str, hs_info: Dict) -> float:
        """키워드 매칭 점수 계산"""
        score = 0.0
        
        # 제품명과 설명 매칭
        if hs_info["description"] in full_text:
            score += 10.0
        
        # 카테고리 키워드 매칭
        category_keywords = self.keyword_rules.get(hs_info["category"], [])
        for keyword in category_keywords:
            if keyword.lower() in full_text.lower():
                score += 5.0
            if keyword.lower() in product_name.lower():
                score += 8.0
        
        # 서브카테고리 키워드 매칭
        subcategory_keywords = self.keyword_rules.get(hs_info["subcategory"], [])
        for keyword in subcategory_keywords:
            if keyword.lower() in full_text.lower():
                score += 3.0
        
        return score
    
    def _calculate_confidence(self, product_name: str, category: str, hs_code: str, full_text: str) -> float:
        """분류 신뢰도 계산"""
        base_confidence = 0.5
        
        # 제품명 명확성
        if len(product_name) > 2:
            base_confidence += 0.2
        
        # 카테고리 매칭 정확도
        if category in ["면류", "식품첨가물", "포장재"]:
            base_confidence += 0.2
        
        # 텍스트 품질
        if len(full_text) > 50:
            base_confidence += 0.1
        
        return min(base_confidence, 1.0)
    
    def get_hs_code_info(self, hs_code: str) -> Optional[Dict]:
        """HS 코드 정보 조회"""
        return self.hs_database.get(hs_code)
    
    def search_hs_codes(self, query: str) -> List[Tuple[str, Dict]]:
        """HS 코드 검색"""
        results = []
        query_lower = query.lower()
        
        for hs_code, info in self.hs_database.items():
            if (query_lower in hs_code.lower() or 
                query_lower in info["description"].lower() or
                query_lower in info["category"].lower()):
                results.append((hs_code, info))
        
        return results
    
    def get_duty_rates(self, hs_code: str, country: str) -> Optional[float]:
        """관세율 조회"""
        info = self.hs_database.get(hs_code)
        if info and "duty_rate" in info:
            return info["duty_rate"].get(country)
        return None
    
    def classify_product(self, product_info: Dict) -> Dict:
        """제품 정보로부터 HS 코드 분류 (app.py에서 호출하는 메서드)"""
        try:
            # 제품명 추출
            product_name = product_info.get('name', '') or product_info.get('product_name', '')
            if not product_name:
                return {
                    'hs_code': None,
                    'description': '제품명이 제공되지 않았습니다.',
                    'confidence': 0.0,
                    'legal_basis': []
                }
            
            # 상세한 제품 정보를 텍스트로 구성
            full_text_parts = [
                product_name,
                product_info.get('description', ''),
                product_info.get('food_type', ''),
                product_info.get('processing_state', ''),
                product_info.get('cooking_status', ''),
                product_info.get('ingredients', ''),
                product_info.get('all_ingredients', ''),
                product_info.get('main_ingredients', ''),
                product_info.get('special_ingredients', ''),
                product_info.get('final_usage', ''),
                product_info.get('packaging_unit', ''),
                product_info.get('packaging_material', ''),
                product_info.get('company_name', ''),
                product_info.get('quantity', ''),
                product_info.get('export_country', '')
            ]
            
            # 빈 값 제거하고 텍스트 구성
            full_text = ' '.join([part for part in full_text_parts if part and part.strip()])
            
            # HS 코드 분류 수행
            results = self.classify_from_ocr_text(full_text, "ko")
            
            if results:
                # 가장 높은 신뢰도의 결과 반환
                best_result = results[0]
                
                # 추가 정보로 신뢰도 보정
                confidence = self._adjust_confidence(best_result.confidence, product_info)
                
                return {
                    'hs_code': best_result.hs_code,
                    'description': best_result.description,
                    'confidence': confidence,
                    'legal_basis': best_result.requirements + best_result.restrictions,
                    'classification_details': {
                        'food_type': product_info.get('food_type', ''),
                        'processing_state': product_info.get('processing_state', ''),
                        'cooking_status': product_info.get('cooking_status', ''),
                        'main_ingredients': product_info.get('main_ingredients', ''),
                        'packaging_material': product_info.get('packaging_material', ''),
                        'export_country': product_info.get('export_country', '')
                    }
                }
            else:
                # 분류 실패 시 제품명 기반 기본 추정
                product_lower = product_name.lower()
                fallback_code = '1905.90'  # 기본: 기타 빵류 및 과자류
                fallback_desc = '기타 빵류 및 과자류'
                
                if any(kw in product_lower for kw in ['초콜릿', 'chocolate', '코코아', 'cocoa']):
                    fallback_code = '1806.20'
                    fallback_desc = '초콜릿 제품'
                elif any(kw in product_lower for kw in ['쿠키', 'cookie', '비스킷', 'biscuit']):
                    fallback_code = '1905.31'
                    fallback_desc = '쿠키 및 비스킷'
                elif any(kw in product_lower for kw in ['라면', 'ramen', '면', 'noodle', '스파게티', 'pasta']):
                    fallback_code = '1902.30'
                    fallback_desc = '면류'
                
                return {
                    'hs_code': fallback_code,
                    'description': f'{fallback_desc} (추정 분류)',
                    'confidence': 0.4,
                    'legal_basis': ['성분표', '영양성분표', '유통기한', '원산지표시'],
                    'classification_details': {
                        'food_type': product_info.get('food_type', ''),
                        'processing_state': product_info.get('processing_state', ''),
                        'cooking_status': product_info.get('cooking_status', ''),
                        'main_ingredients': product_info.get('main_ingredients', ''),
                        'packaging_material': product_info.get('packaging_material', ''),
                        'export_country': product_info.get('export_country', '')
                    }
                }
                
        except Exception as e:
            self.logger.error(f"제품 분류 실패: {e}")
            return {
                'hs_code': None,
                'description': f'분류 중 오류 발생: {str(e)}',
                'confidence': 0.0,
                'legal_basis': []
            }
    
    def _adjust_confidence(self, base_confidence: float, product_info: Dict) -> float:
        """제품 정보의 상세도에 따라 신뢰도 조정"""
        confidence = base_confidence
        
        # 상세 정보가 많을수록 신뢰도 증가
        detail_fields = [
            'food_type', 'processing_state', 'cooking_status', 
            'main_ingredients', 'packaging_material', 'export_country'
        ]
        
        filled_fields = sum(1 for field in detail_fields if product_info.get(field, '').strip())
        confidence += min(0.2, filled_fields * 0.03)  # 최대 0.2까지 증가
        
        # 특정 키워드가 있으면 신뢰도 증가
        if any(keyword in str(product_info).lower() for keyword in ['라면', '면류', 'noodle', 'ramen']):
            confidence += 0.1
        
        return min(confidence, 1.0)

# 데모용 샘플 데이터
DEMO_OCR_TEXTS = {
    "라면": """
    제품명: 김치라면
    제조사: 농심
    성분: 밀가루, 김치, 향신료
    중량: 120g
    유통기한: 2025년 12월 31일
    원산지: 한국
    """,
    
    "스파게티": """
    Product: Premium Spaghetti
    Brand: Barilla
    Ingredients: Durum wheat, water
    Weight: 500g
    Expiry: 2026-06-30
    Origin: Italy
    """,
    
    "식품첨가물": """
    产品名: 食品添加剂
    品牌: 食品科技
    成分: 防腐剂, 色素
    用途: 面条制作
    有效期: 2025年12月31日
    """
}

def demo_hs_classification():
    """HS 코드 분류 데모"""
    print("🏷️ HS 코드 자동 분류 시스템 데모")
    print("=" * 50)
    
    classifier = HSClassifier()
    
    for product_type, ocr_text in DEMO_OCR_TEXTS.items():
        print(f"\n📦 제품 유형: {product_type}")
        print(f"📝 OCR 텍스트: {ocr_text[:100]}...")
        
        # 언어 감지
        if any(char in ocr_text for char in "가나다라마바사"):
            language = "ko"
        elif any(char in ocr_text for char in "一丁七万三上"):
            language = "zh"
        else:
            language = "en"
        
        # HS 코드 분류
        results = classifier.classify_from_ocr_text(ocr_text, language)
        
        if results:
            for result in results:
                print(f"🏷️ HS 코드: {result.hs_code}")
                print(f"📋 설명: {result.description}")
                print(f"📊 신뢰도: {result.confidence:.2f}")
                print(f"📁 카테고리: {result.category} > {result.subcategory}")
                print(f"✅ 요구사항: {', '.join(result.requirements)}")
                print(f"⚠️ 제한사항: {', '.join(result.restrictions)}")
        else:
            print("❌ 분류 결과 없음")
        
        print("-" * 30)

if __name__ == "__main__":
    # 데모 실행
    demo_hs_classification()
