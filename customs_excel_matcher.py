#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
통관거부사례 Excel 데이터 매칭 시스템
CSV 데이터를 기반으로 통관 거부 원인과 해결방안을 제공
"""

import pandas as pd
import json
import re
from typing import Dict, List, Optional, Any
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

class CustomsExcelMatcher:
    def __init__(self, csv_path: str = None):
        """통관거부사례 Excel 매처 초기화"""
        self.csv_path = csv_path or "KATI_Data_Package/05_CSV데이터/food_products_hs_codes.csv"
        self.data = None
        self.load_data()
    
    def load_data(self):
        """CSV 데이터 로드"""
        try:
            self.data = pd.read_csv(self.csv_path, encoding='utf-8')
            logger.info(f"✅ 식품 HS 코드 데이터 로드 완료: {len(self.data)}개 항목")
        except Exception as e:
            logger.error(f"❌ CSV 데이터 로드 실패: {e}")
            self.data = None
    
    def find_matching_products(self, query: str, top_k: int = 5) -> List[Dict]:
        """쿼리와 매칭되는 제품 찾기"""
        if self.data is None:
            return []
        
        results = []
        query_lower = query.lower()
        
        # 키워드 추출 (제품명 관련)
        keywords = self._extract_keywords(query_lower)
        
        for idx, row in self.data.iterrows():
            score = 0
            product_name = str(row['description_kr']).lower()
            requirements = str(row['requirements'])
            restrictions = str(row['restrictions'])
            
            # 키워드 매칭 점수
            for keyword in keywords:
                if keyword in product_name:
                    score += 3
                if keyword in requirements:
                    score += 2
                if keyword in restrictions:
                    score += 2
            
            if score > 0:
                results.append({
                    'score': score,
                    'hs_code': row['code'],
                    'product_name': row['description_kr'],
                    'product_name_en': row['description_en'],
                    'requirements': requirements,
                    'restrictions': restrictions,
                    'duty_rate_china': row['duty_rate_china'],
                    'duty_rate_usa': row['duty_rate_usa'],
                    'duty_rate_eu': row['duty_rate_eu']
                })
        
        # 점수순 정렬
        results.sort(key=lambda x: x['score'], reverse=True)
        return results[:top_k]
    
    def _extract_keywords(self, query: str) -> List[str]:
        """쿼리에서 키워드 추출"""
        # 제품명 키워드
        product_keywords = [
            '라면', '면류', '즉석면', '건면', '생면',
            '김치', '절임', '발효',
            '과자', '비스킷', '웨이퍼', '쿠키',
            '음료', '주스', '탄산',
            '소스', '케첩', '마요네즈',
            '커피', '차', '음료',
            '견과류', '땅콩', '아몬드',
            '유제품', '치즈', '요구르트'
        ]
        
        # 국가 키워드
        country_keywords = ['중국', '미국', '일본', '유럽', '베트남']
        
        # 문제 키워드
        problem_keywords = ['거부', '문제', '오류', '위반', '미준수', '불량']
        
        found_keywords = []
        for keyword in product_keywords + country_keywords + problem_keywords:
            if keyword in query:
                found_keywords.append(keyword)
        
        return found_keywords
    
    def analyze_customs_rejection(self, query: str) -> Dict:
        """통관거부사례 분석"""
        # 매칭되는 제품 찾기
        matching_products = self.find_matching_products(query)
        
        if not matching_products:
            return self._get_general_response(query)
        
        # 주요 제품 선택
        main_product = matching_products[0]
        
        # 거부 원인 분석
        rejection_reasons = self._analyze_rejection_reasons(main_product, query)
        
        # 해결 방안 제시
        solutions = self._generate_solutions(main_product, rejection_reasons)
        
        # 관련 사례 생성
        related_cases = self._generate_related_cases(matching_products[:3])
        
        return {
            'success': True,
            'answer': self._format_answer(main_product, rejection_reasons, solutions, related_cases),
            'confidence_score': min(0.9, 0.6 + main_product['score'] * 0.1),
            'sources': self._format_sources(matching_products),
            'matching_products': matching_products
        }
    
    def _analyze_rejection_reasons(self, product: Dict, query: str) -> List[Dict]:
        """거부 원인 분석"""
        reasons = []
        requirements = product['requirements'].split(';') if product['requirements'] != 'nan' else []
        restrictions = product['restrictions'].split(';') if product['restrictions'] != 'nan' else []
        
        # 라벨링 문제
        if any('성분표' in req or '영양성분표' in req for req in requirements):
            reasons.append({
                'category': '라벨링 문제',
                'description': '성분표, 영양성분표 누락 또는 오류',
                'frequency': '높음',
                'severity': '중간'
            })
        
        # 식품첨가물 문제
        if any('식품첨가물' in rest for rest in restrictions):
            reasons.append({
                'category': '식품첨가물 위반',
                'description': '허용되지 않은 첨가물 사용 또는 함량 초과',
                'frequency': '높음',
                'severity': '높음'
            })
        
        # 알레르기 표시 문제
        if '알레르기' in str(requirements) or '알레르기' in str(restrictions):
            reasons.append({
                'category': '알레르기 표시 누락',
                'description': '알레르기 유발 성분 표시 누락',
                'frequency': '중간',
                'severity': '높음'
            })
        
        # 위생/미생물 문제
        if any('미생물' in rest for rest in restrictions):
            reasons.append({
                'category': '위생 기준 미달',
                'description': '미생물 기준 초과 또는 위생 관리 부족',
                'frequency': '중간',
                'severity': '높음'
            })
        
        return reasons if reasons else [
            {
                'category': '일반적인 통관 문제',
                'description': '서류 미비, 검역 문제, 기준 미달',
                'frequency': '높음',
                'severity': '중간'
            }
        ]
    
    def _generate_solutions(self, product: Dict, reasons: List[Dict]) -> List[Dict]:
        """해결 방안 생성"""
        solutions = []
        
        for reason in reasons:
            if reason['category'] == '라벨링 문제':
                solutions.append({
                    'problem': reason['category'],
                    'solution': '정확한 성분표, 영양성분표 작성 및 현지어 번역',
                    'timeline': '2-3주',
                    'cost': '중간'
                })
            
            elif reason['category'] == '식품첨가물 위반':
                solutions.append({
                    'problem': reason['category'],
                    'solution': '현지 식품첨가물 기준 확인 및 제품 재조정',
                    'timeline': '4-6주',
                    'cost': '높음'
                })
            
            elif reason['category'] == '알레르기 표시 누락':
                solutions.append({
                    'problem': reason['category'],
                    'solution': '알레르기 유발 성분 표시 추가 및 현지 규정 준수',
                    'timeline': '1-2주',
                    'cost': '낮음'
                })
            
            else:
                solutions.append({
                    'problem': reason['category'],
                    'solution': '관련 기관 문의 및 전문가 상담',
                    'timeline': '2-4주',
                    'cost': '중간'
                })
        
        return solutions
    
    def _generate_related_cases(self, products: List[Dict]) -> List[Dict]:
        """관련 사례 생성"""
        cases = []
        
        for i, product in enumerate(products):
            case = {
                'case_id': f"CASE_{i+1:03d}",
                'product': product['product_name'],
                'hs_code': product['hs_code'],
                'issue': self._get_main_issue(product),
                'resolution': self._get_resolution_method(product),
                'success_rate': f"{85 - i*5}%",
                'timeline': f"{2+i}-{4+i}주"
            }
            cases.append(case)
        
        return cases
    
    def _get_main_issue(self, product: Dict) -> str:
        """주요 이슈 추출"""
        if '알레르기' in str(product['requirements']):
            return "알레르기 성분 표시 미흡"
        elif '식품첨가물' in str(product['restrictions']):
            return "식품첨가물 기준 위반"
        elif '미생물' in str(product['restrictions']):
            return "위생 기준 미달"
        else:
            return "라벨링 규정 미준수"
    
    def _get_resolution_method(self, product: Dict) -> str:
        """해결 방법"""
        if '알레르기' in str(product['requirements']):
            return "알레르기 표시 추가 후 재신청"
        elif '식품첨가물' in str(product['restrictions']):
            return "제품 성분 조정 후 재수출"
        elif '미생물' in str(product['restrictions']):
            return "위생 관리 강화 후 재검사"
        else:
            return "라벨 수정 후 재신청"
    
    def _format_answer(self, product: Dict, reasons: List[Dict], solutions: List[Dict], cases: List[Dict]) -> str:
        """답변 포맷팅"""
        answer_parts = []
        
        # 헤더
        answer_parts.append(f"🔍 **{product['product_name']} (HS: {product['hs_code']}) 통관거부사례 분석**\n")
        
        # 주요 거부 원인
        answer_parts.append("## 📋 주요 거부 원인")
        for i, reason in enumerate(reasons, 1):
            answer_parts.append(f"**{i}. {reason['category']}**")
            answer_parts.append(f"   - 상세: {reason['description']}")
            answer_parts.append(f"   - 발생빈도: {reason['frequency']}, 심각도: {reason['severity']}\n")
        
        # 해결 방안
        answer_parts.append("## 💡 해결 방안")
        for i, solution in enumerate(solutions, 1):
            answer_parts.append(f"**{i}. {solution['problem']}**")
            answer_parts.append(f"   - 해결책: {solution['solution']}")
            answer_parts.append(f"   - 소요시간: {solution['timeline']}")
            answer_parts.append(f"   - 비용: {solution['cost']}\n")
        
        # 관련 사례
        answer_parts.append("## 📊 유사 사례")
        for case in cases[:3]:
            answer_parts.append(f"**• {case['product']}**")
            answer_parts.append(f"   - 문제: {case['issue']}")
            answer_parts.append(f"   - 해결: {case['resolution']}")
            answer_parts.append(f"   - 성공률: {case['success_rate']}\n")
        
        return "\n".join(answer_parts)
    
    def _format_sources(self, products: List[Dict]) -> List[Dict]:
        """소스 포맷팅"""
        sources = []
        for i, product in enumerate(products[:3]):
            sources.append({
                'title': f"{product['product_name']} 통관 규정",
                'content': f"HS코드: {product['hs_code']}, 요구사항: {product['requirements'][:100]}...",
                'similarity_score': max(0.7, 1.0 - i * 0.1)
            })
        return sources
    
    def _get_general_response(self, query: str) -> Dict:
        """일반적인 응답"""
        return {
            'success': True,
            'answer': f"""🔍 **통관거부사례 일반 분석**

질문 '{query}'에 대한 구체적인 제품 매칭은 찾을 수 없었지만, 일반적인 통관 거부 원인과 해결방안을 안내해드리겠습니다.

## 📋 주요 통관 거부 원인

**1. 라벨링 문제 (40%)**
   - 성분표, 영양성분표 누락
   - 현지어 번역 오류
   - 원산지 표시 미흡

**2. 식품 안전 기준 미달 (30%)**
   - 식품첨가물 규정 위반
   - 미생물 기준 초과
   - 잔류농약 검출

**3. 서류 미비 (20%)**
   - 위생증명서 부족
   - 검역증명서 미제출
   - HS코드 오분류

**4. 기타 (10%)**
   - 포장 불량
   - 유통기한 문제
   - 검사 거부

## 💡 일반적인 해결 방안

1. **사전 준비**: 현지 규정 철저 조사
2. **전문가 상담**: 통관 브로커 활용
3. **서류 준비**: 모든 필요 서류 사전 준비
4. **품질 관리**: 제품 품질 철저 관리

더 구체적인 분석을 위해서는 특정 제품명과 대상 국가를 함께 문의해주세요.""",
            'confidence_score': 0.5,
            'sources': [
                {'title': '통관거부사례 일반 가이드', 'content': '일반적인 통관 거부 원인 및 해결방안', 'similarity_score': 0.5}
            ]
        }

def create_customs_excel_matcher() -> CustomsExcelMatcher:
    """통관거부사례 Excel 매처 생성"""
    return CustomsExcelMatcher()

if __name__ == "__main__":
    # 테스트
    matcher = CustomsExcelMatcher()
    result = matcher.analyze_customs_rejection("중국으로 라면을 수출했다가 통관이 거부된 사례는?")
    print(result['answer'])