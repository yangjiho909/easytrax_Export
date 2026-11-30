#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
🤖 로컬 RAG 기반 AI 어시스턴트 라우터
- KATI Enhanced RAG 시스템을 활용한 AI 어시스턴트
- 규제지식 데이터베이스 기반 응답 생성
"""

import os
import json
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)

class LocalRAGRouter:
    """로컬 RAG 기반 AI 어시스턴트 라우터"""
    
    def __init__(self, rag_engine):
        self.rag_engine = rag_engine
        self.rag_system = rag_engine  # rag_system 속성으로도 접근 가능하게 설정
        self.regulations_data = self._load_regulations_data()
        
        # 국가별 키워드 매핑 (지원 국가: 중국, 미국)
        self.country_keywords = {
            # 지원 국가
            '중국': ['중국', '중화인민공화국', 'China', '시진핑', '베이징', '상해', '광저우', 'CFDA', 'NMPA', '중국세관', '중국 정부'],
            '미국': ['미국', '미합중국', 'USA', 'US', 'America', 'FDA', '워싱턴', '뉴욕', 'USDA', 'CBP', '미국 정부'],
            
            # 미지원 국가 (감지만 하고 지원하지 않음 메시지 반환)
            '일본': ['일본', 'Japan', '도쿄', '오사카', 'MHLW', 'JETRO', '후생노동성', '일본 정부'],
            '유럽': ['유럽', 'EU', 'Europe', '유럽연합', 'EC', '브뤼셀', 'EFSA', 'EMA', '유럽의회', '유럽위원회'],
            '영국': ['영국', 'UK', 'Britain', '런던', 'MHRA', 'HSE', 'DEFRA', '영국 정부'],
            '캐나다': ['캐나다', 'Canada', '오타와', '토론토', 'Health Canada', 'CFIA', '캐나다 정부'],
            '호주': ['호주', 'Australia', '시드니', '멜버른', 'TGA', 'FSANZ', '호주 정부'],
            '베트남': ['베트남', 'Vietnam', '하노이', '호치민', '베트남 정부'],
            '태국': ['태국', 'Thailand', '방콕', '태국 정부'],
            '인도네시아': ['인도네시아', 'Indonesia', '자카르타', '인도네시아 정부'],
            '인도': ['인도', 'India', '뉴델리', '뭄바이', '인도 정부'],
            '러시아': ['러시아', 'Russia', '모스크바', '러시아 정부']
        }
        
        # 지원하는 국가 목록
        self.supported_countries = ['중국', '미국']
        
        logger.info("[OK] 로컬 RAG 기반 AI 어시스턴트 초기화 완료")
    
    def _load_regulations_data(self) -> Dict:
        """규제 데이터 로드 - 이제 RAG 시스템에서 벡터화된 마크다운 데이터를 사용"""
        try:
            # 벡터화된 마크다운 데이터는 RAG 시스템에서 직접 처리됨
            # 여기서는 기본 메타데이터만 반환
            if self.rag_system and hasattr(self.rag_system, 'documents'):
                regulation_count = len([doc for doc in self.rag_system.documents 
                                      if doc.get('metadata', {}).get('type') == 'regulation'])
                logger.info(f"규제 데이터 로드 완료: {regulation_count}개 항목 (벡터화된 마크다운)")
                return {'regulation_source': 'vectorized_markdown', 'count': regulation_count}
            else:
                logger.warning("RAG 시스템이 초기화되지 않았습니다")
                return {}
        except Exception as e:
            logger.error(f"규제 데이터 로드 실패: {e}")
            return {}
    
    def _detect_country(self, query: str) -> Optional[str]:
        """질문에서 국가 감지"""
        query_lower = query.lower()
        
        # 국가별 키워드 매칭 (정확도 순서대로)
        for country, keywords in self.country_keywords.items():
            for keyword in keywords:
                if keyword.lower() in query_lower:
                    logger.info(f"🌍 감지된 국가: {country} (키워드: {keyword})")
                    return country
        
        return None
    
    def _filter_results_by_country(self, results: List, detected_country: str) -> List:
        """검색 결과를 감지된 국가별로 필터링 및 재정렬"""
        if not detected_country:
            return results
        
        country_results = []
        other_results = []
        
        for result in results:
            # 결과 내용에서 해당 국가 키워드 확인
            content = ""
            if hasattr(result, 'content'):
                content = result.content.lower()
            else:
                # 백업: 다른 가능한 속성들 시도
                content = getattr(result, 'page_content', '').lower()
            
            # 감지된 국가의 키워드가 결과에 포함되어 있으면 우선순위 부여
            country_mentioned = False
            for keyword in self.country_keywords.get(detected_country, []):
                if keyword.lower() in content:
                    country_mentioned = True
                    break
            
            if country_mentioned:
                country_results.append(result)
            else:
                other_results.append(result)
        
        # 해당 국가 결과를 앞에, 나머지를 뒤에 배치
        filtered_results = country_results + other_results[:max(0, 10-len(country_results))]
        
        if country_results:
            logger.info(f"📊 {detected_country} 관련 결과: {len(country_results)}개, 기타: {len(other_results)}개")
        
        return filtered_results
    
    def _format_rag_results(self, results, query: str) -> str:
        """RAG 검색 결과를 자연어로 변환"""
        if not results:
            return "관련 통관거부 사례를 찾을 수 없습니다."
        
        answer_parts = []
        answer_parts.append(f"🔍 '{query}' 관련 통관거부사례 분석")
        answer_parts.append("")
        
        for i, result in enumerate(results[:3], 1):
            answer_parts.append(f"═══════════════════════")
            answer_parts.append(f"📋 사례 {i} (유사도: {result.get('similarity_score', result.score if hasattr(result, 'score') else 0.5):.3f})")
            answer_parts.append(f"═══════════════════════")
            
            # 메타데이터 처리 - result가 dict일 수도 있고 SearchResult 객체일 수도 있음
            if isinstance(result, dict):
                metadata = result
            else:
                metadata = getattr(result, 'metadata', result.__dict__ if hasattr(result, '__dict__') else {})
            
            # 사례 정보 출력
            answer_parts.append(f"품목: {metadata.get('품목', '정보 없음')}")
            answer_parts.append(f"수입국: {metadata.get('수입국', '정보 없음')}")
            answer_parts.append(f"원산지: {metadata.get('원산지', '정보 없음')}")
            if metadata.get('HS CODE'):
                answer_parts.append(f"HS코드: {metadata.get('HS CODE')}")
            if metadata.get('발생일자'):
                answer_parts.append(f"발생월: {metadata.get('발생일자')}")
            
            # 문제사유들 정리
            reasons = []
            for j in range(1, 8):
                reason_key = f'문제사유{j}'
                if metadata.get(reason_key) and str(metadata.get(reason_key)) != 'nan':
                    reasons.append(f"  - {metadata.get(reason_key)}")
            
            if reasons:
                answer_parts.append("")
                answer_parts.append("❌ 문제사유:")
                answer_parts.extend(reasons)
            
            # 조치사항
            if metadata.get('조치사항') and str(metadata.get('조치사항')) != 'nan':
                answer_parts.append("")
                answer_parts.append("💡 조치사항:")
                answer_parts.append(f"  - {metadata.get('조치사항')}")
            
            answer_parts.append("")
        
        # 개선 제안
        answer_parts.append("═══════════════════════")
        answer_parts.append("🛡️ 예방책")
        answer_parts.append("═══════════════════════")
        answer_parts.append("  - 사전 확인: 수입국 규정 사전 검토 및 전문가 상담")
        answer_parts.append("  - 라벨링: 수입국 라벨링 규정 철저 준수")
        answer_parts.append("  - 품질관리: 제조 과정 위생 기준 강화")
        answer_parts.append("  - 서류 준비: 필요한 인증서류 사전 준비")
        
        return "\n".join(answer_parts)
    
    def _generate_gemini_response(self, query: str, tab_type: str) -> str:
        """Gemini API를 통한 자연어 응답 생성"""
        try:
            # Gemini API 키 확인
            import os
            api_key = os.getenv('GEMINI_API_KEY')
            if not api_key:
                return None
            
            # Gemini API 호출
            import requests
            
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash-8b:generateContent?key={api_key}"
            
            # 프롬프트 구성
            if tab_type == "regulations":
                system_prompt = """당신은 국제 무역 규제 전문가입니다. 중국과 미국의 식품 수출 규제에 대해 정확하고 실용적인 정보를 제공해주세요. 
                
반드시 다음 형식으로 답변하세요:
🇨🇳/🇺🇸 [국가] [제품] 수출 규제 기준

📋 주요 요구사항:
• [구체적인 요구사항들]

📄 필요서류:
• [필요한 서류들]

⚠️ 주의사항:
• [중요한 주의사항들]

실제 최신 규제 정보를 바탕으로 답변해주세요."""
            else:
                system_prompt = "통관거부 사례에 대한 전문가로서 실용적인 정보를 제공해주세요."
            
            payload = {
                "contents": [
                    {
                        "parts": [
                            {"text": f"{system_prompt}\n\n질문: {query}"}
                        ]
                    }
                ]
            }
            
            response = requests.post(url, json=payload, timeout=10)
            
            if response.status_code == 200:
                result = response.json()
                if 'candidates' in result and len(result['candidates']) > 0:
                    content = result['candidates'][0]['content']['parts'][0]['text']
                    return content
            
            return None
        except Exception as e:
            logger.warning(f"Gemini API 호출 실패: {e}")
            return None
    
    
    def answer(self, query: str, tab_type: str = "customs") -> Dict[str, Any]:
        """질문에 대한 답변 생성"""
        try:
            logger.info(f"로컬 RAG AI 어시스턴트 쿼리: [{tab_type}] {query}")
            
            # 탭 타입에 따른 분기 처리
            if tab_type == "regulations":
                # 규제정보 탭: 규제지식 우선 검색
                answer = self._search_regulations(query)
                return {
                    'answer': answer,
                    'tab_type': tab_type,
                    'sources': self._get_sources(query),
                    'confidence_score': 0.8,
                    'is_fallback': False
                }
            else:
                # 통관정보 탭: TF-IDF 시스템 우선 시도
                try:
                    # TF-IDF 매처 import
                    from customs_tfidf_matcher import get_tfidf_matcher
                    
                    tfidf_matcher = get_tfidf_matcher()
                    if tfidf_matcher and tfidf_matcher.data is not None:
                        # TF-IDF 시스템으로 답변 생성
                        similar_cases = tfidf_matcher.find_similar_cases(query, top_k=5)
                        if similar_cases and len(similar_cases) > 0:
                            # TF-IDF 결과를 자연어로 변환
                            answer = self._format_rag_results(similar_cases, query)
                            sources = [{'title': f"통관거부사례 #{case.get('번호', 'N/A')} - {case.get('품목', '알 수 없음')}", 
                                      'relevance': case.get('similarity_score', 0.5)} 
                                     for case in similar_cases[:3]]
                            
                            logger.info(f"[OK] TF-IDF 매칭 성공: {len(similar_cases)}개 사례 발견")
                            return {
                                'answer': answer,
                                'tab_type': tab_type,
                                'sources': sources,
                                'confidence_score': similar_cases[0].get('similarity_score', 0.7),
                                'is_fallback': False
                            }
                except ImportError as e:
                    logger.warning(f"TF-IDF 매처 로드 실패: {e}")
                except Exception as e:
                    logger.warning(f"TF-IDF 시스템 쿼리 실패: {e}")
                
                # 통관거부사례는 TF-IDF만 사용하므로 RAG 시스템 건너뛰기
                logger.info("통관거부사례: TF-IDF 시스템만 사용, RAG 시스템 건너뛰기")
                
                # 모든 시스템 실패시 폴백
                answer = self._search_customs(query)
            
            return {
                'answer': answer,
                'tab_type': tab_type,
                'sources': self._get_sources(query),
                'confidence_score': 0.7,
                'is_fallback': True
            }
            
        except Exception as e:
            logger.error(f"로컬 RAG AI 어시스턴트 오류: {e}")
            return {
                'answer': f"죄송합니다. 질문을 처리하는 중 오류가 발생했습니다: {str(e)}",
                'tab_type': tab_type,
                'sources': [],
                'confidence_score': 0.1,
                'is_fallback': True
            }
    
    def _search_regulations(self, query: str) -> str:
        """규제지식 검색 - 벡터화된 마크다운 데이터 우선 검색"""
        try:
            # 1차: RAG 시스템을 통한 벡터 검색
            if self.rag_system:
                try:
                    rag_results = self.rag_system.search(query, top_k=3)
                    if rag_results:
                        logger.info(f"RAG 검색 결과: {len(rag_results)}개")
                        # 규제정보 문서만 필터링 (source가 'regulation_data'인 경우)
                        regulation_results = []
                        for result in rag_results:
                            metadata = getattr(result, 'metadata', {})
                            source_type = metadata.get('source', '')
                            logger.info(f"결과 source: {source_type}, 스코어: {getattr(result, 'score', 0)}")
                            
                            # regulation_data 또는 type이 regulation인 경우 포함
                            if source_type == 'regulation_data' or metadata.get('type') == 'regulation':
                                regulation_results.append(result)
                        
                        logger.info(f"규제정보 필터링 결과: {len(regulation_results)}개")
                        
                        if regulation_results:
                            # 찾은 규제정보를 Gemini를 통해 자연어로 가공
                            context_text = ""
                            for i, result in enumerate(regulation_results[:2], 1):
                                content = getattr(result, 'content', str(result))
                                context_text += f"\n[규제정보 {i}]\n{content[:500]}...\n"
                            
                            enhanced_query = f"""다음 규제정보를 바탕으로 '{query}'에 대해 답변해주세요:
                            
                            {context_text}
                            
                            질문: {query}"""
                            
                            logger.info(f"Gemini 호출 시작 - 쿼리 길이: {len(enhanced_query)}")
                            gemini_response = self._generate_gemini_response(enhanced_query, "regulations")
                            if gemini_response:
                                logger.info(f"Gemini 응답 성공 - 응답 길이: {len(gemini_response)}")
                                return self._clean_markdown(gemini_response)
                            else:
                                logger.warning("Gemini 응답이 None이거나 빈 문자열")
                        else:
                            logger.info("규제정보 필터링 결과 없음 - customs_data만 검색됨")
                except Exception as e:
                    logger.warning(f"RAG 규제 검색 실패: {e}")
            
            # NotebookLM 방식: DB에 정보가 없으면 "정보 없음"으로 응답
            return self._no_information_response(query)
        except Exception as e:
            return f"규제 정보 검색 중 오류가 발생했습니다: {str(e)}"
    
    def _search_customs(self, query: str) -> str:
        """통관 관련 검색 - DB에서만 정보 제공"""
        # RAG 시스템에서 통관 데이터 검색 시도
        if hasattr(self, 'rag_system') and self.rag_system:
            try:
                results = self.rag_system.search(query, search_type="hybrid", top_k=3)
                if results:
                    return self._format_rag_results(results, query)
            except Exception as e:
                logger.warning(f"통관 RAG 검색 실패: {e}")
        
        # DB에 정보가 없으면 정보 없음 응답
        return self._no_information_response(query)
    
    def _no_information_response(self, query: str) -> str:
        """NotebookLM 방식: DB에 정보가 없을 때의 응답"""
        return f"""질문: {query}

죄송합니다. 현재 데이터베이스에서 해당 질문에 대한 정보를 찾을 수 없습니다.

이용 가능한 정보:
• 미국(US) 수출 규제 정보
• 중국(CH) 수출 규제 정보
• 기존 통관거부사례 데이터

더 구체적인 질문을 시도해보시거나, 관련 기관에 직접 문의해주세요."""
    
    
    def _clean_markdown(self, text: str) -> str:
        """Markdown 기호만 제거하고 내용은 보존"""
        import re
        
        if not text:
            return text
            
        # **bold** 제거 (내용은 보존)
        text = re.sub(r'\*\*(.*?)\*\*', r'\1', text)
        
        # ### 제목 기호만 제거 (내용은 보존)  
        text = re.sub(r'^#+\s*', '', text, flags=re.MULTILINE)
        
        # • 기호를 - 로 변경
        text = text.replace('•', '-')
        
        # 일부 이모지만 제거 (국기 이모지 등)
        text = re.sub(r'[🇺🇸🇨🇳🔍📋💡🛡️⚠️✅❌]', '', text)
        
        # 과도한 줄바꿈만 정리
        text = re.sub(r'\n{3,}', '\n\n', text)
        
        return text.strip()
    
    def _get_sources(self, query: str) -> List[Dict]:
        """출처 정보"""
        return [
            {
                "title": "중국 식품안전법",
                "url": "http://www.nmpa.gov.cn",
                "relevance": 0.9
            },
            {
                "title": "미국 FDA 규정",
                "url": "https://www.fda.gov",
                "relevance": 0.9
            }
        ]
    
    def health_check(self) -> Dict[str, Any]:
        """시스템 상태 확인"""
        return {
            'status': 'healthy',
            'database': 'local_rag',
            'gemini_api': 'not_available',
            'regulations_count': len(self.regulations_data),
            'rag_engine': self.rag_engine is not None,
            'timestamp': datetime.now().isoformat()
        }
