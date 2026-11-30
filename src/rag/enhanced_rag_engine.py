#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
🚀 향상된 RAG (Retrieval-Augmented Generation) 엔진
Gemini 기반 2단계 파이프라인:
1. 사용자 질문 → Gemini 분석 → 최적화된 검색어 생성
2. 벡터 DB 검색 → Gemini 답변 생성 → 사용자 응답
"""

import os
import logging
import time
import json
from typing import List, Dict, Any, Optional, Union
from dataclasses import dataclass

# 기존 RAG 컴포넌트 import
from .rag_engine import RAGEngine, RAGResponse, RAGContext
from .vector_store import SearchResult, Document

logger = logging.getLogger(__name__)

@dataclass
class QueryAnalysis:
    """Gemini가 분석한 질문 구조"""
    intent: str  # 'labeling', 'customs', 'export', 'certification', 'general'
    keywords: List[str]  # 핵심 키워드
    optimized_query: str  # 최적화된 검색어
    category: str  # 'regulations', 'customs_cases', 'standards'
    confidence: float  # 분석 신뢰도
    context_info: Dict[str, Any]  # 추가 컨텍스트

@dataclass
class EnhancedRAGResponse:
    """향상된 RAG 응답"""
    query_id: str
    original_question: str
    analysis: QueryAnalysis
    answer: str
    sources: List[Document]
    confidence_score: float
    processing_time: float
    search_results: List[SearchResult]
    reasoning: str  # Gemini의 답변 생성 과정
    generated_at: str

class KATIEnhancedRAGAdapter:
    """기존 KATIEnhancedRAG 시스템을 새로운 RAG 인터페이스에 맞추는 어댑터"""
    
    def __init__(self, kati_rag_engine):
        """
        KATIEnhancedRAG를 RAGEngine 인터페이스로 변환
        
        Args:
            kati_rag_engine: KATIEnhancedRAG 인스턴스
        """
        self.kati_rag = kati_rag_engine
        self.logger = logging.getLogger(__name__)
    
    def query(self, question: str, top_k: Optional[int] = None, 
              threshold: Optional[float] = None, filters: Optional[Dict[str, Any]] = None):
        """KATI RAG 엔진을 표준 RAG 인터페이스로 호출"""
        try:
            # KATIEnhancedRAG의 search 메서드 사용
            search_results = self.kati_rag.search(
                query=question,
                search_type="hybrid",
                top_k=top_k or 10
            )
            
            if not search_results:
                # 빈 응답 생성
                from .rag_engine import RAGResponse
                return RAGResponse(
                    query_id=f"kati_adapter_{int(time.time() * 1000)}",
                    answer="관련 정보를 찾을 수 없습니다.",
                    sources=[],
                    confidence_score=0.0,
                    processing_time=0.0,
                    search_results=[],
                    generated_at=time.strftime('%Y-%m-%d %H:%M:%S')
                )
            
            # 기본 답변 생성 (KATI RAG 시스템의 답변 사용)
            answer = self.kati_rag.generate_enhanced_answer(question, search_results)
            
            # RAGResponse 형식으로 변환
            from .rag_engine import RAGResponse
            from .vector_store import Document, SearchResult
            
            # 검색 결과를 표준 형식으로 변환
            sources = []
            standard_results = []
            
            for result in search_results:
                # Document 객체 생성
                doc = Document(
                    id=str(hash(result.content[:50])),  # 간단한 ID 생성
                    content=result.content,
                    metadata=result.metadata or {}
                )
                sources.append(doc)
                
                # SearchResult 객체 생성 (rank 매개변수 추가)
                search_result = SearchResult(
                    document=doc,
                    score=getattr(result, 'score', 0.5),
                    rank=len(standard_results)  # 순서대로 rank 할당
                )
                standard_results.append(search_result)
            
            return RAGResponse(
                query_id=f"kati_adapter_{int(time.time() * 1000)}",
                answer=answer,
                sources=sources[:5],  # 최대 5개
                confidence_score=standard_results[0].score if standard_results else 0.5,
                processing_time=0.0,  # KATI RAG에서 시간 정보를 제공하지 않음
                search_results=standard_results,
                generated_at=time.strftime('%Y-%m-%d %H:%M:%S')
            )
            
        except Exception as e:
            self.logger.error(f"KATI RAG 어댑터 오류: {e}")
            # 오류 시 빈 응답 반환
            from .rag_engine import RAGResponse
            return RAGResponse(
                query_id=f"kati_adapter_error_{int(time.time() * 1000)}",
                answer=f"죄송합니다. 검색 중 오류가 발생했습니다: {str(e)}",
                sources=[],
                confidence_score=0.0,
                processing_time=0.0,
                search_results=[],
                generated_at=time.strftime('%Y-%m-%d %H:%M:%S')
            )

class EnhancedRAGEngine:
    """Gemini 기반 향상된 RAG 엔진"""
    
    def __init__(self, base_rag_engine: RAGEngine, gemini_client=None):
        """
        향상된 RAG 엔진 초기화
        
        Args:
            base_rag_engine: 기존 RAG 엔진
            gemini_client: Gemini API 클라이언트
        """
        self.base_rag = base_rag_engine
        self.gemini = gemini_client
        self.logger = logging.getLogger(__name__)
        
        # 국가 설정 로딩
        self.countries_config = self._load_countries_config()
        
        # Gemini 프롬프트 템플릿
        self.analysis_prompt_template = """
당신은 한국의 수출입 규제 및 관세 전문가입니다. 사용자의 질문을 분석하여 최적의 검색 전략을 제공해주세요.

사용자 질문: "{question}"

다음 형식으로 분석해주세요:

1. 질문 의도 (intent): 
   - labeling: 라벨링/영양성분표 관련
   - customs: 통관/세관 관련  
   - export: 일반 수출 절차
   - certification: 인증/승인 관련
   - tariff: 관세율/HS코드 관련
   - general: 일반적인 질문
   - meta_query: 시스템의 기능, 정체성, 사용법에 대한 질문
   - out_of_scope: 수출과 관련 없는 주제의 질문

2. 핵심 키워드 (최대 5개): 검색에 가장 효과적인 단어들

3. 최적화된 검색어: 벡터 검색에 적합하도록 재구성된 질문

4. 카테고리:
   - regulations: 법령/규정
   - customs_cases: 통관거부사례  
   - standards: 표준/기준
   - procedures: 절차/가이드

5. 신뢰도 (0.0-1.0): 분석의 확실성

JSON 형식으로 응답해주세요:
{{
  "intent": "",
  "keywords": [],
  "optimized_query": "",
  "category": "",
  "confidence": 0.0,
  "context_info": {{}}
}}
"""

        self.generation_prompt_template = """
당신은 한국의 수출입 규제 전문가입니다. 검색된 문서를 바탕으로 사용자 질문에 정확하고 실용적인 답변을 제공해주세요.

원래 질문: "{original_question}"
분석된 의도: {intent}
검색 키워드: {keywords}

검색된 관련 문서:
{context_documents}

답변 작성 지침:
1. **먼저 검색된 문서가 사용자의 원래 질문과 직접적으로 관련 있는지 판단하세요**
2. **만약 문서들의 관련성이 낮거나, 문서 내용으로 질문에 답변할 수 없다면, 절대 답변을 억지로 만들지 마세요.** 대신 "죄송하지만, 문의하신 내용에 대한 정확한 정보를 찾을 수 없습니다."라고 답변하세요
3. 질문한 국가/지역에 대한 정보가 없다면 이를 명확히 안내
4. 현재 데이터베이스에서 제공 가능한 국가(중국, 미국) 안내  
5. 검색된 문서가 질문과 관련이 있을 때만 구체적인 정보 활용
6. 불확실한 정보는 명시적으로 표기하고 추가 확인 필요 사항 안내

**중요**: 
- 질문에서 요구한 국가/지역의 규정이 검색 결과에 없으면, 다른 국가 정보를 제공하지 말고 "해당 국가 정보를 찾을 수 없습니다"라고 명확히 안내하세요
- 관련 없는 정보로 답변을 억지로 만들지 마세요

답변을 작성해주세요:
"""

    def analyze_question(self, question: str) -> QueryAnalysis:
        """1단계: Gemini로 사용자 질문 분석"""
        try:
            if not self.gemini:
                # Gemini가 없는 경우 기본 분석
                return self._fallback_analysis(question)
            
            prompt = self.analysis_prompt_template.format(question=question)
            
            # Gemini API 호출 (올바른 메서드 사용)
            if hasattr(self.gemini, 'generate_content'):
                response = self.gemini.generate_content(prompt)
            elif hasattr(self.gemini, 'generate'):
                response = self.gemini.generate(prompt)
            elif hasattr(self.gemini, 'ask'):
                response = self.gemini.ask(prompt)
            else:
                # Gemini 메서드를 찾을 수 없는 경우 폴백
                raise Exception("Gemini 클라이언트에서 적절한 생성 메서드를 찾을 수 없습니다")
            
            if hasattr(response, 'text'):
                response_text = response.text
            else:
                response_text = str(response)
            
            # JSON 파싱
            try:
                # JSON 부분만 추출
                start_idx = response_text.find('{')
                end_idx = response_text.rfind('}') + 1
                json_str = response_text[start_idx:end_idx]
                
                analysis_data = json.loads(json_str)
                
                return QueryAnalysis(
                    intent=analysis_data.get('intent', 'general'),
                    keywords=analysis_data.get('keywords', []),
                    optimized_query=analysis_data.get('optimized_query', question),
                    category=analysis_data.get('category', 'regulations'),
                    confidence=analysis_data.get('confidence', 0.5),
                    context_info=analysis_data.get('context_info', {})
                )
                
            except json.JSONDecodeError as e:
                self.logger.warning(f"Gemini 응답 JSON 파싱 실패: {e}")
                return self._fallback_analysis(question)
                
        except Exception as e:
            self.logger.error(f"질문 분석 실패: {e}")
            return self._fallback_analysis(question)
    
    def _fallback_analysis(self, question: str) -> QueryAnalysis:
        """Gemini 실패 시 기본 분석"""
        # 키워드 기반 의도 판단
        question_lower = question.lower()
        
        if any(keyword in question_lower for keyword in ['라벨', '영양성분', '성분표', '표시']):
            intent = 'labeling'
            category = 'regulations'
        elif any(keyword in question_lower for keyword in ['통관', '세관', '거부', '반송']):
            intent = 'customs'
            category = 'customs_cases'
        elif any(keyword in question_lower for keyword in ['관세', 'hs', 'hs코드']):
            intent = 'tariff'
            category = 'standards'
        elif any(keyword in question_lower for keyword in ['인증', '승인', '허가']):
            intent = 'certification'
            category = 'procedures'
        else:
            intent = 'general'
            category = 'regulations'
        
        # 단순 키워드 추출
        keywords = [word for word in question.split() if len(word) > 1][:5]
        
        return QueryAnalysis(
            intent=intent,
            keywords=keywords,
            optimized_query=question,
            category=category,
            confidence=0.6,
            context_info={}
        )
    
    def enhanced_query(self, question: str, top_k: Optional[int] = None, 
                      threshold: Optional[float] = None) -> EnhancedRAGResponse:
        """향상된 RAG 쿼리 실행"""
        start_time = time.time()
        query_id = f"enhanced_rag_{int(time.time() * 1000)}"
        
        try:
            # 1단계: 질문 분석
            self.logger.info(f"1단계: 질문 분석 시작 - {question}")
            analysis = self.analyze_question(question)
            self.logger.info(f"분석 결과: {analysis.intent}, 키워드: {analysis.keywords}")
            
            # 메타 질문 처리 (검색 없이 직접 답변)
            if analysis.intent in ['meta_query', 'out_of_scope']:
                return self._handle_special_query(question, analysis, start_time, query_id)
            
            # 2단계: 최적화된 검색
            self.logger.info(f"2단계: 벡터 검색 시작 - {analysis.optimized_query}")
            filters = {'category': analysis.category} if analysis.category else None
            
            rag_response = self.base_rag.query(
                question=analysis.optimized_query,
                top_k=top_k or 10,
                threshold=threshold or 0.0,
                filters=filters
            )
            
            # 신뢰도 기반 결과 필터링
            MIN_CONFIDENCE_THRESHOLD = 0.4  # 40% 미만은 제외
            filtered_results = [
                result for result in rag_response.search_results 
                if result.score >= MIN_CONFIDENCE_THRESHOLD
            ]
            
            self.logger.info(f"검색 결과 필터링: {len(rag_response.search_results)}개 → {len(filtered_results)}개 (임계값: {MIN_CONFIDENCE_THRESHOLD})")
            
            # 3단계: Gemini로 답변 생성
            self.logger.info("3단계: Gemini 답변 생성 시작")
            enhanced_answer = self._generate_enhanced_answer(
                question, analysis, filtered_results
            )
            
            processing_time = time.time() - start_time
            
            return EnhancedRAGResponse(
                query_id=query_id,
                original_question=question,
                analysis=analysis,
                answer=enhanced_answer['answer'],
                sources=rag_response.sources,
                confidence_score=self._calculate_enhanced_confidence(analysis, rag_response),
                processing_time=processing_time,
                search_results=filtered_results,  # 필터링된 결과 사용
                reasoning=enhanced_answer.get('reasoning', ''),
                generated_at=time.strftime('%Y-%m-%d %H:%M:%S')
            )
            
        except Exception as e:
            self.logger.error(f"향상된 RAG 쿼리 실패: {e}")
            
            # 폴백: 기본 RAG 사용
            try:
                basic_response = self.base_rag.query(question, top_k, threshold)
                return EnhancedRAGResponse(
                    query_id=query_id,
                    original_question=question,
                    analysis=self._fallback_analysis(question),
                    answer=basic_response.answer,
                    sources=basic_response.sources,
                    confidence_score=basic_response.confidence_score * 0.7,  # 폴백이므로 신뢰도 감소
                    processing_time=time.time() - start_time,
                    search_results=basic_response.search_results,
                    reasoning="기본 RAG 시스템 사용 (Gemini 처리 실패)",
                    generated_at=time.strftime('%Y-%m-%d %H:%M:%S')
                )
            except Exception as fallback_error:
                self.logger.error(f"폴백 처리도 실패: {fallback_error}")
                return self._create_error_response(query_id, question, str(e))
    
    def _generate_enhanced_answer(self, question: str, analysis: QueryAnalysis, 
                                search_results: List[SearchResult]) -> Dict[str, str]:
        """3단계: Gemini로 향상된 답변 생성"""
        try:
            if not self.gemini or not search_results:
                return {
                    'answer': self._create_basic_answer_with_context(question, search_results),
                    'reasoning': '기본 템플릿 기반 답변 생성'
                }
            
            # 검색 결과를 컨텍스트로 정리하고 관련성 체크
            context_docs = []
            countries_in_question = self._extract_countries_from_question(question)
            countries_in_results = set()
            
            for result in search_results[:5]:  # 상위 5개 결과만 사용
                doc_text = f"문서: {result.document.metadata.get('title', '제목 없음')}\n"
                doc_text += f"내용: {result.document.content[:500]}...\n"
                doc_text += f"관련성: {result.score:.3f}\n"
                context_docs.append(doc_text)
                
                # 결과 문서에 포함된 국가들 추출
                doc_countries = self._extract_countries_from_text(
                    result.document.content + " " + result.document.metadata.get('title', '')
                )
                countries_in_results.update(doc_countries)
            
            context_text = "\n---\n".join(context_docs)
            
            # 질문한 국가와 검색 결과의 국가가 일치하지 않으면 경고 추가
            if countries_in_question and not countries_in_results.intersection(countries_in_question):
                missing_countries = ", ".join(countries_in_question)
                available_countries = ", ".join(countries_in_results) if countries_in_results else "중국, 미국"
                context_text += f"\n\n**중요 알림**: 질문하신 '{missing_countries}' 관련 정보를 찾을 수 없습니다. 현재 데이터베이스에서 제공 가능한 국가는 {available_countries}입니다."
            
            prompt = self.generation_prompt_template.format(
                original_question=question,
                intent=analysis.intent,
                keywords=", ".join(analysis.keywords),
                context_documents=context_text
            )
            
            # Gemini API 호출 (디버깅 및 개선된 메서드 감지)
            self.logger.info(f"Gemini 객체 타입: {type(self.gemini)}")
            self.logger.info(f"Gemini 객체 메서드: {[m for m in dir(self.gemini) if not m.startswith('_')]}")
            
            try:
                if hasattr(self.gemini, 'generate_content') and callable(getattr(self.gemini, 'generate_content')):
                    self.logger.info("generate_content 메서드 사용")
                    response = self.gemini.generate_content(prompt)
                elif hasattr(self.gemini, 'generate') and callable(getattr(self.gemini, 'generate')):
                    self.logger.info("generate 메서드 사용")  
                    response = self.gemini.generate(prompt)
                elif hasattr(self.gemini, 'ask') and callable(getattr(self.gemini, 'ask')):
                    self.logger.info("ask 메서드 사용")
                    response = self.gemini.ask(prompt)
                else:
                    # 모든 가능한 메서드 이름 시도
                    possible_methods = ['generate_content', 'generate', 'ask', 'query', 'predict', 'chat', 'complete']
                    used_method = None
                    
                    for method_name in possible_methods:
                        if hasattr(self.gemini, method_name) and callable(getattr(self.gemini, method_name)):
                            method = getattr(self.gemini, method_name)
                            self.logger.info(f"{method_name} 메서드를 시도합니다")
                            try:
                                response = method(prompt)
                                used_method = method_name
                                break
                            except Exception as e:
                                self.logger.warning(f"{method_name} 메서드 실패: {e}")
                                continue
                    
                    if not used_method:
                        available_methods = [m for m in dir(self.gemini) if not m.startswith('_') and callable(getattr(self.gemini, m, None))]
                        raise Exception(f"Gemini 클라이언트에서 적절한 생성 메서드를 찾을 수 없습니다. 사용 가능한 메서드: {available_methods}")
            except Exception as method_error:
                self.logger.error(f"Gemini API 메서드 호출 오류: {method_error}")
                raise
            
            if hasattr(response, 'text'):
                answer = response.text.strip()
            else:
                answer = str(response).strip()
            
            return {
                'answer': answer,
                'reasoning': f"Gemini가 {len(search_results)}개 문서를 분석하여 생성한 답변"
            }
            
        except Exception as e:
            self.logger.error(f"Gemini 답변 생성 실패: {e}")
            return {
                'answer': self._create_basic_answer_with_context(question, search_results),
                'reasoning': f'Gemini 답변 생성 실패, 기본 답변 사용: {str(e)}'
            }
    
    def _create_basic_answer(self, search_results: List[SearchResult]) -> str:
        """기본 답변 생성 (Gemini 실패 시) - 하위 호환성"""
        return self._create_basic_answer_with_context("", search_results)
    
    def _create_basic_answer_with_context(self, question: str, search_results: List[SearchResult]) -> str:
        """컨텍스트를 고려한 기본 답변 생성 (Gemini 실패 시)"""
        if not search_results:
            return "죄송합니다. 관련 정보를 찾을 수 없습니다."
        
        # 질문에서 국가/지역 추출
        countries_in_question = self._extract_countries_from_question(question) if question else set()
        countries_in_results = set()
        
        # 검색 결과에서 국가/지역 추출
        for result in search_results:
            doc_countries = self._extract_countries_from_text(
                result.document.content + " " + result.document.metadata.get('title', '')
            )
            countries_in_results.update(doc_countries)
        
        # 설정에서 지원되는 국가 목록 가져오기
        supported_countries = set(self.countries_config.get('supported_countries', {}).keys())
        
        # 국가 불일치 체크 - 지원되지 않는 국가 질문인지 확인
        if countries_in_question:
            unsupported_countries = countries_in_question - supported_countries
            
            if unsupported_countries:
                return self._generate_unsupported_country_message(unsupported_countries)
            
            # 지원되는 국가이지만 검색 결과에서 해당 국가 정보를 찾지 못한 경우
            elif not countries_in_results.intersection(countries_in_question):
                missing_countries = ", ".join(countries_in_question)
                return f"""죄송합니다. **{missing_countries}** 관련 구체적인 정보를 찾을 수 없습니다.

해당 국가는 지원 가능한 국가이지만, 질문하신 구체적인 내용에 대한 정보가 데이터베이스에서 검색되지 않았습니다.

다른 키워드로 다시 질문해보시거나, 더 구체적인 질문을 해주시면 도움이 될 수 있습니다.

예시 질문:
- "{missing_countries} 라벨링 규정"
- "{missing_countries} 수출 절차"
- "{missing_countries} 통관 요구사항"
"""
        
        # 관련 정보가 있는 경우 기존 방식대로 답변
        answer_parts = ["검색된 관련 정보를 바탕으로 답변드립니다:\n"]
        
        for i, result in enumerate(search_results[:3], 1):
            title = result.document.metadata.get('title', f'문서 {i}')
            content = result.document.content[:300]
            answer_parts.append(f"{i}. {title}\n{content}...\n")
        
        return "\n".join(answer_parts)
    
    def _calculate_enhanced_confidence(self, analysis: QueryAnalysis, 
                                     rag_response: RAGResponse) -> float:
        """향상된 신뢰도 계산"""
        base_confidence = rag_response.confidence_score
        analysis_confidence = analysis.confidence
        
        # 검색 결과 품질 평가
        result_quality = min(len(rag_response.search_results) / 5.0, 1.0)
        
        # 가중 평균으로 최종 신뢰도 계산
        enhanced_confidence = (
            base_confidence * 0.4 + 
            analysis_confidence * 0.3 + 
            result_quality * 0.3
        )
        
        return min(enhanced_confidence, 1.0)
    
    def _create_error_response(self, query_id: str, question: str, error_msg: str) -> EnhancedRAGResponse:
        """오류 응답 생성"""
        return EnhancedRAGResponse(
            query_id=query_id,
            original_question=question,
            analysis=QueryAnalysis(
                intent='error',
                keywords=[],
                optimized_query=question,
                category='general',
                confidence=0.0,
                context_info={'error': error_msg}
            ),
            answer=f"죄송합니다. 시스템 오류로 인해 답변을 생성할 수 없습니다.\n오류: {error_msg}",
            sources=[],
            confidence_score=0.0,
            processing_time=0.0,
            search_results=[],
            reasoning=f"시스템 오류: {error_msg}",
            generated_at=time.strftime('%Y-%m-%d %H:%M:%S')
        )
    
    def _extract_countries_from_question(self, question: str) -> set:
        """질문에서 국가/지역명 추출"""
        # 설정에서 국가명 매핑 가져오기
        country_patterns = self.countries_config.get('all_countries', {})
        
        detected_countries = set()
        question_lower = question.lower()
        
        for country, patterns in country_patterns.items():
            if any(pattern.lower() in question_lower for pattern in patterns):
                detected_countries.add(country)
        
        return detected_countries
    
    def _load_countries_config(self) -> Dict[str, Any]:
        """국가 설정 파일 로딩"""
        try:
            config_path = os.path.join(
                os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 
                'config', 
                'countries_config.json'
            )
            
            if os.path.exists(config_path):
                with open(config_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            else:
                self.logger.warning(f"국가 설정 파일을 찾을 수 없습니다: {config_path}")
                return self._get_default_config()
        except Exception as e:
            self.logger.error(f"국가 설정 로딩 실패: {e}")
            return self._get_default_config()
    
    def _get_default_config(self) -> Dict[str, Any]:
        """기본 설정 반환 (fallback)"""
        return {
            "supported_countries": {
                "중국": {
                    "name_ko": "중국",
                    "patterns": ["중국", "china", "chinese"],
                    "services": ["라벨링 규정", "통관절차"],
                    "example_questions": ["중국 라벨링 규정이 뭐야?"]
                },
                "미국": {
                    "name_ko": "미국", 
                    "patterns": ["미국", "usa", "us"],
                    "services": ["FDA 규정", "라벨링 요구사항"],
                    "example_questions": ["미국 FDA 규정 알려줘"]
                }
            },
            "all_countries": {
                "유럽": ["유럽", "europe", "eu"],
                "중국": ["중국", "china", "chinese"],
                "미국": ["미국", "usa", "us"]
            }
        }
    
    def _extract_countries_from_text(self, text: str) -> set:
        """텍스트에서 국가/지역명 추출"""
        # 설정에서 국가명 매핑 가져오기
        country_patterns = self.countries_config.get('all_countries', {})
        
        detected_countries = set()
        text_lower = text.lower()
        
        for country, patterns in country_patterns.items():
            if any(pattern.lower() in text_lower for pattern in patterns):
                detected_countries.add(country)
        
        return detected_countries
    
    def _generate_unsupported_country_message(self, unsupported_countries: set) -> str:
        """미지원 국가에 대한 메시지 생성"""
        try:
            config = self.countries_config
            supported_countries = config.get('supported_countries', {})
            messages = config.get('messages', {}).get('unsupported', {})
            
            # 지원 불가능한 국가 리스트
            unsupported_list = ", ".join(unsupported_countries)
            
            # 지원 가능한 국가 리스트
            supported_list = ", ".join(supported_countries.keys())
            
            # 지원 가능한 서비스 정보 생성
            services_info = []
            for country_name, country_info in supported_countries.items():
                services = ", ".join(country_info.get('services', []))
                service_line = messages.get('service_template', "✅ **{country}**: {services}").format(
                    country=country_name, services=services
                )
                services_info.append(service_line)
            
            # 예시 질문 생성
            example_questions = []
            for country_info in supported_countries.values():
                for question in country_info.get('example_questions', [])[:2]:  # 최대 2개
                    example_line = messages.get('example_template', '- "{question}"').format(
                        question=question
                    )
                    example_questions.append(example_line)
            
            # 최종 메시지 생성
            template = messages.get('template', 
                "죄송합니다. **{countries}** 관련 규제정보는 현재 지원하지 않습니다.\n\n" +
                "**현재 지원 가능한 국가**: {supported_list}\n\n" +
                "지원 가능한 규제정보:\n{services_info}\n\n" +
                "예시 질문:\n{example_questions}\n\n" +
                "다른 국가의 정보가 필요하시면 해당 국가의 공식 무역기관이나 전문 컨설팅 업체에 문의하시기 바랍니다."
            )
            
            return template.format(
                countries=unsupported_list,
                supported_list=supported_list,
                services_info="\n".join(services_info),
                example_questions="\n".join(example_questions)
            )
            
        except Exception as e:
            self.logger.error(f"미지원 국가 메시지 생성 실패: {e}")
            # fallback 메시지
            return f"죄송합니다. **{', '.join(unsupported_countries)}** 관련 규제정보는 현재 지원하지 않습니다."
    
    def _handle_special_query(self, question: str, analysis: QueryAnalysis, start_time: float, query_id: str) -> EnhancedRAGResponse:
        """메타 질문이나 범위 외 질문 처리"""
        processing_time = time.time() - start_time
        
        if analysis.intent == 'meta_query':
            # 시스템 기능 안내
            config = self.countries_config
            supported_countries = config.get('supported_countries', {})
            
            answer = f"""안녕하세요! 저는 한국의 수출 규제정보 전문 AI 어시스턴트입니다.

**현재 답변 가능한 주제들:**

🇨🇳 **중국 수출 규제정보**
- 라벨링 규정 및 요구사항
- 비관세장벽 이슈
- 통관 절차 및 서류

🇺🇸 **미국 수출 규제정보**  
- FDA 라벨링 요구사항
- 식품 표기 규정
- 수입 절차

**예시 질문들:**
- "중국 라벨링 규정이 뭐야?"
- "미국 FDA 규정 알려줘"
- "중국 비관세장벽 이슈는?"

**현재 지원하지 않는 것:**
- 유럽, 일본, 동남아 등 기타 국가 규제정보
- 일반적인 대화나 수출과 무관한 주제

궁금한 규제정보가 있으시면 언제든 질문해주세요! 🚀"""

        else:  # out_of_scope
            answer = """죄송합니다. 문의하신 내용은 수출 규제정보와 관련이 없어 답변드리기 어렵습니다.

**제가 도움드릴 수 있는 분야:**
- 중국/미국 수출 규제정보
- 라벨링 요구사항  
- 통관 절차 및 서류
- 비관세장벽 관련 이슈

수출 규제와 관련된 질문이 있으시면 언제든 말씀해 주세요!"""

        return EnhancedRAGResponse(
            query_id=query_id,
            original_question=question,
            analysis=analysis,
            answer=answer,
            sources=[],
            confidence_score=1.0,  # 시스템 정보는 100% 확실
            processing_time=processing_time,
            search_results=[],
            reasoning="메타 질문 또는 범위 외 질문으로 직접 답변 제공",
            generated_at=time.strftime('%Y-%m-%d %H:%M:%S')
        )

# 사용 예시 및 테스트 코드
if __name__ == "__main__":
    # 테스트 코드는 실제 운영에서는 제거
    print("향상된 RAG 엔진 모듈 로드됨")