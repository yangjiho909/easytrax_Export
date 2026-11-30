#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TF-IDF 벡터화를 이용한 통관거부사례 매칭 시스템
"""

import pandas as pd
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import re
import logging

logger = logging.getLogger(__name__)

class CustomsTFIDFMatcher:
    def __init__(self, excel_path: str = "customsExcel (5).xlsx"):
        """TF-IDF 기반 통관거부사례 매칭 시스템"""
        self.excel_path = excel_path
        self.data = None
        self.vectorizer = None
        self.tfidf_matrix = None
        self.text_data = []
        
        self.load_and_prepare_data()
    
    def load_and_prepare_data(self):
        """데이터 로드 및 TF-IDF 준비"""
        try:
            # Excel 데이터 로드
            self.data = pd.read_excel(self.excel_path)
            logger.info(f"✅ 통관거부사례 데이터 로드: {len(self.data)}개 사례")
            
            # 텍스트 데이터 준비 (품목 + 문제사유 + 조치사항)
            for idx, row in self.data.iterrows():
                text_parts = []
                
                # 품목
                if pd.notna(row['품목']):
                    text_parts.append(str(row['품목']))
                
                # 수입국
                if pd.notna(row['수입국']):
                    text_parts.append(str(row['수입국']))
                
                # 모든 문제사유
                for i in range(1, 8):
                    reason_col = f'문제사유{i}'
                    if reason_col in row and pd.notna(row[reason_col]):
                        text_parts.append(str(row[reason_col]))
                
                # 조치사항
                if pd.notna(row['조치사항']):
                    text_parts.append(str(row['조치사항']))
                
                combined_text = ' '.join(text_parts)
                self.text_data.append(combined_text)
            
            # TF-IDF 벡터화
            self.vectorizer = TfidfVectorizer(
                max_features=1000,
                stop_words=None,  # 한국어 불용어 없이
                ngram_range=(1, 2),  # 1-gram, 2-gram 사용
                min_df=1,  # 최소 문서 빈도
                max_df=0.8  # 최대 문서 빈도
            )
            
            self.tfidf_matrix = self.vectorizer.fit_transform(self.text_data)
            logger.info(f"✅ TF-IDF 벡터화 완료: {self.tfidf_matrix.shape}")
            
        except Exception as e:
            logger.error(f"❌ 데이터 준비 실패: {e}")
            self.data = None
    
    def find_similar_cases(self, query: str, top_k: int = 5):
        """쿼리와 가장 유사한 사례들 찾기"""
        if self.data is None or self.vectorizer is None:
            return []
        
        try:
            # 쿼리 벡터화
            query_vector = self.vectorizer.transform([query])
            
            # 코사인 유사도 계산
            similarities = cosine_similarity(query_vector, self.tfidf_matrix).flatten()
            
            # 상위 k개 인덱스
            top_indices = similarities.argsort()[-top_k:][::-1]
            
            results = []
            for idx in top_indices:
                # 항상 상위 유사 사례들을 반환 (유사도가 0이어도 표시)
                case_data = self.data.iloc[idx].to_dict()
                case_data['similarity_score'] = float(similarities[idx])
                case_data['combined_text'] = self.text_data[idx]
                results.append(case_data)
            
            return results
            
        except Exception as e:
            logger.error(f"❌ 유사도 계산 실패: {e}")
            return []
    
    def format_response(self, query: str, similar_cases: list) -> dict:
        """응답 포맷팅"""
        if not similar_cases:
            return {
                'success': False,
                'answer': f"'{query}'와 관련된 통관거부사례를 찾을 수 없습니다.",
                'confidence_score': 0.0,
                'sources': [],
                'matched_cases': []
            }
        
        # 가장 유사한 사례
        top_case = similar_cases[0]
        
        answer_parts = []
        # 유사도에 따라 메시지 조정
        if top_case['similarity_score'] > 0.1:
            answer_parts.append(f"🔍 **'{query}' 관련 통관거부사례 분석**\n")
        else:
            answer_parts.append(f"🔍 **'{query}' 관련 유사 통관거부사례 (참고용)**\n")
            answer_parts.append("⚠️ *완전히 일치하는 사례는 없지만, 가장 유사한 사례들을 제공합니다.*\n")
        
        # 최고 유사도 사례 상세 정보
        answer_parts.append("## 📋 가장 유사한 거부사례")
        answer_parts.append(f"**사례번호**: #{top_case['번호']}")
        answer_parts.append(f"**품목**: {top_case['품목']}")
        answer_parts.append(f"**수입국**: {top_case['수입국']}")
        answer_parts.append(f"**HS코드**: {top_case['HS CODE']}")
        answer_parts.append(f"**발생월**: {top_case['발생일자']}")
        answer_parts.append(f"**유사도**: {top_case['similarity_score']:.3f}\n")
        
        # 문제사유들
        answer_parts.append("## ❌ 문제사유")
        reasons = []
        for i in range(1, 8):
            reason_col = f'문제사유{i}'
            if pd.notna(top_case.get(reason_col)):
                reasons.append(f"• {top_case[reason_col]}")
        
        if reasons:
            answer_parts.extend(reasons)
        else:
            answer_parts.append("• 문제사유 정보 없음")
        answer_parts.append("")
        
        # 조치사항
        answer_parts.append("## 💡 조치사항")
        if pd.notna(top_case.get('조치사항')):
            answer_parts.append(f"• {top_case['조치사항']}")
        else:
            answer_parts.append("• 조치사항 정보 없음")
        answer_parts.append("")
        
        # 기타 유사 사례들 (간략히)
        if len(similar_cases) > 1:
            answer_parts.append("## 📊 기타 유사사례")
            for i, case in enumerate(similar_cases[1:4], 2):  # 2-4위
                answer_parts.append(f"**{i}. {case['품목']}** ({case['수입국']}) - 유사도: {case['similarity_score']:.3f}")
            answer_parts.append("")
        
        # 예방책 제안
        answer_parts.append("## 🛡️ 예방책")
        prevention_tips = self.generate_prevention_tips(top_case)
        answer_parts.extend(prevention_tips)
        
        # 소스 정보
        sources = []
        for i, case in enumerate(similar_cases[:3]):
            sources.append({
                'title': f"통관거부사례 #{case['번호']} - {case['품목']}",
                'content': f"{case['수입국']} 수출 시 문제 발생",
                'similarity_score': case['similarity_score']
            })
        
        return {
            'success': True,
            'answer': "\n".join(answer_parts),
            'confidence_score': min(0.9, similar_cases[0]['similarity_score'] * 2),
            'sources': sources,
            'matched_cases': similar_cases[:3]
        }
    
    def generate_prevention_tips(self, case: dict) -> list:
        """예방책 생성"""
        tips = []
        
        # 문제사유를 분석해서 예방책 제안
        all_reasons = ""
        for i in range(1, 8):
            reason_col = f'문제사유{i}'
            if pd.notna(case.get(reason_col)):
                all_reasons += str(case[reason_col]) + " "
        
        all_reasons_lower = all_reasons.lower()
        
        if "알레르겐" in all_reasons_lower or "알레르기" in all_reasons_lower:
            tips.append("• **알레르겐 표시**: 모든 알레르기 유발 성분을 명확히 표시")
        
        if "식품첨가물" in all_reasons_lower or "첨가물" in all_reasons_lower:
            tips.append("• **첨가물 관리**: 수입국 허용 첨가물 목록 사전 확인")
        
        if "미생물" in all_reasons_lower or "균수" in all_reasons_lower:
            tips.append("• **위생관리**: 제조 과정 위생 기준 강화 및 정기 검사")
        
        if "미승인" in all_reasons_lower or "동물성" in all_reasons_lower:
            tips.append("• **원료 검증**: 수입국에서 승인된 원료만 사용")
        
        if "라벨" in all_reasons_lower or "표시" in all_reasons_lower:
            tips.append("• **라벨링**: 수입국 라벨링 규정 철저 준수")
        
        if not tips:
            tips.append("• **사전 검토**: 수입국 규정 사전 확인 및 전문가 상담")
            tips.append("• **품질관리**: 제품 품질 관리 시스템 강화")
        
        return tips
    
    def analyze_query(self, query: str) -> dict:
        """쿼리 분석 및 응답 생성"""
        logger.info(f"TF-IDF 통관거부사례 분석: {query}")
        
        # 유사한 사례 검색
        similar_cases = self.find_similar_cases(query, top_k=5)
        
        # 응답 생성
        response = self.format_response(query, similar_cases)
        
        logger.info(f"분석 완료: {len(similar_cases)}개 유사사례 발견")
        return response

# 전역 매처 인스턴스
tfidf_matcher = None

def get_tfidf_matcher():
    """TF-IDF 매처 인스턴스 반환"""
    global tfidf_matcher
    if tfidf_matcher is None:
        tfidf_matcher = CustomsTFIDFMatcher()
    return tfidf_matcher

if __name__ == "__main__":
    # 테스트
    matcher = CustomsTFIDFMatcher()
    
    # 테스트 쿼리들
    test_queries = [
        "중국으로 라면을 수출했다가 거부된 사례",
        "호주 비스킷 알레르겐 문제",
        "미생물 균수 초과로 거부",
        "식품첨가물 문제"
    ]
    
    for query in test_queries:
        print("=" * 80)
        print(f"쿼리: {query}")
        print("=" * 80)
        result = matcher.analyze_query(query)
        print(result['answer'])
        print("\n")