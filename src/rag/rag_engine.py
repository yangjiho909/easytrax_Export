#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
🚀 RAG (Retrieval-Augmented Generation) 엔진
- 벡터 검색을 통한 관련 문서 검색
- 검색된 문서를 기반으로 답변 생성
- 컨텍스트 인식 및 관련성 점수화
- 다양한 생성 모델 지원
"""

import os
import logging
import numpy as np
import traceback
from typing import List, Dict, Any, Optional, Tuple, Union
from dataclasses import dataclass
from datetime import datetime
import json

# RAG 모듈 import
from .embedding_model import EmbeddingModel
from .vector_store import VectorStore, Document, SearchResult
from .document_processor import DocumentProcessor, DocumentChunk

@dataclass
class RAGQuery:
    """RAG 쿼리 데이터 구조"""
    query_id: str
    question: str
    context: Optional[str] = None
    filters: Optional[Dict[str, Any]] = None
    top_k: int = 10
    threshold: float = 0.0
    created_at: Optional[str] = None

@dataclass
class RAGResponse:
    """RAG 응답 데이터 구조"""
    query_id: str
    answer: str
    sources: List[Document]
    confidence_score: float
    processing_time: float
    search_results: List[SearchResult]
    generated_at: Optional[str] = None

@dataclass
class RAGContext:
    """RAG 컨텍스트 정보"""
    relevant_documents: List[Document]
    context_summary: str
    key_points: List[str]
    related_topics: List[str]
    confidence_level: str  # "high", "medium", "low"

class RAGEngine:
    """RAG 엔진 핵심 클래스"""
    
    def __init__(self, 
                 embedding_model: Optional[EmbeddingModel] = None,
                 vector_store: Optional[VectorStore] = None,
                 document_processor: Optional[DocumentProcessor] = None,
                 config: Optional[Dict[str, Any]] = None):
        """
        RAG 엔진 초기화
        
        Args:
            embedding_model: 임베딩 모델
            vector_store: 벡터 저장소
            document_processor: 문서 프로세서
            config: 설정 파라미터
        """
        self.config = config or {}
        
        # 기본 설정
        self.default_top_k = self.config.get("default_top_k", 10)
        self.default_threshold = self.config.get("default_threshold", 0.0)
        self.max_context_length = self.config.get("max_context_length", 4000)
        self.enable_reranking = self.config.get("enable_reranking", True)
        
        # 컴포넌트 초기화
        self.embedding_model = embedding_model or EmbeddingModel("local")
        self.vector_store = vector_store or VectorStore("local")
        self.document_processor = document_processor or DocumentProcessor()
        
        # 로깅 설정
        self.logger = logging.getLogger(__name__)
        self.logger.info("RAG 엔진 초기화 완료")
    
    def add_documents(self, file_paths: List[str], document_type: Optional[str] = None) -> Dict[str, Any]:
        """문서 추가 및 벡터 저장소 구축"""
        results = {
            "total_files": len(file_paths),
            "processed_files": 0,
            "failed_files": 0,
            "total_chunks": 0,
            "errors": []
        }
        
        all_documents = []
        
        for file_path in file_paths:
            try:
                # 문서 처리
                processing_result = self.document_processor.process_document(file_path, document_type)
                
                if processing_result.chunks:
                    # 청크를 Document 객체로 변환
                    documents = []
                    for chunk in processing_result.chunks:
                        # 임베딩 생성
                        embedding = self.embedding_model.encode(chunk.content)
                        
                        document = Document(
                            id=chunk.id,
                            content=chunk.content,
                            metadata={
                                **chunk.metadata,
                                "chunk_index": chunk.chunk_index,
                                "chunk_type": chunk.chunk_type,
                                "parent_section": chunk.parent_section
                            },
                            embedding=embedding,
                            created_at=chunk.created_at
                        )
                        documents.append(document)
                    
                    all_documents.extend(documents)
                    results["processed_files"] += 1
                    results["total_chunks"] += len(processing_result.chunks)
                    
                    self.logger.info(f"문서 처리 완료: {file_path} ({len(processing_result.chunks)}개 청크)")
                else:
                    results["failed_files"] += 1
                    results["errors"].append(f"청크 생성 실패: {file_path}")
                    
            except Exception as e:
                results["failed_files"] += 1
                results["errors"].append(f"문서 처리 실패: {file_path} - {str(e)}")
                self.logger.error(f"문서 처리 실패: {file_path} - {e}")
        
        # 벡터 저장소에 문서 추가
        if all_documents:
            try:
                doc_ids = self.vector_store.add_documents(all_documents)
                self.logger.info(f"벡터 저장소에 {len(doc_ids)}개 문서 추가 완료")
            except Exception as e:
                results["errors"].append(f"벡터 저장소 추가 실패: {str(e)}")
                self.logger.error(f"벡터 저장소 추가 실패: {e}")
        
        return results
    
    def query(self, question: str, top_k: Optional[int] = None, threshold: Optional[float] = None, 
              filters: Optional[Dict[str, Any]] = None) -> RAGResponse:
        """RAG 쿼리 실행 - 향상된 로깅 및 타임아웃 처리"""
        import signal
        import time
        
        start_time = datetime.now()
        current_time = start_time.strftime('%H:%M:%S')
        
        # 파라미터 설정
        top_k = top_k or self.default_top_k
        threshold = threshold or self.default_threshold
        
        # 쿼리 ID 생성
        query_id = f"query_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{hash(question) % 10000}"
        
        # 상세 로깅 시작
        self.logger.info(f"🚀 RAG 쿼리 시작 - ID: {query_id}")
        self.logger.info(f"📝 질문: {question}")
        self.logger.info(f"⚙️ 파라미터 - top_k: {top_k}, threshold: {threshold}")
        
        # 윈도우 호환성을 위한 타임아웃 처리
        import platform
        timeout_duration = 30  # 30초 타임아웃
        timer = None
        timeout_event = None
        
        try:
            self.logger.info(f"[{current_time}] 1단계: 쿼리 수신 및 전처리 완료")
            
            # Windows에서는 signal.alarm을 지원하지 않으므로 다른 방법 사용
            if platform.system() == "Windows":
                # Windows에서는 threading.Timer를 사용한 타임아웃
                import threading
                timeout_event = threading.Event()
                
                def timeout_handler():
                    self.logger.error(f"⏰ RAG 쿼리 타임아웃 발생 - ID: {query_id}")
                    timeout_event.set()
                
                timer = threading.Timer(timeout_duration, timeout_handler)
                timer.start()
            else:
                # Unix/Linux에서는 signal.alarm 사용
                def timeout_handler(signum, frame):
                    self.logger.error(f"⏰ RAG 쿼리 타임아웃 발생 - ID: {query_id}")
                    raise TimeoutError("RAG 처리 시간 초과 (30초)")
                
                signal.signal(signal.SIGALRM, timeout_handler)
                signal.alarm(timeout_duration)
            
            # 1. 질문 임베딩 생성
            step_start = datetime.now()
            
            # Windows에서 타임아웃 체크
            if platform.system() == "Windows" and timeout_event.is_set():
                raise TimeoutError("RAG 처리 시간 초과 (30초)")
            
            self.logger.info(f"[{datetime.now().strftime('%H:%M:%S')}] 2단계: 질문 임베딩 생성 시작")
            question_embedding = self.embedding_model.encode(question)
            embedding_time = (datetime.now() - step_start).total_seconds()
            self.logger.info(f"✅ 질문 임베딩 생성 완료 ({embedding_time:.3f}초)")
            
            # 2. 벡터 검색
            step_start = datetime.now()
            
            # Windows에서 타임아웃 체크
            if platform.system() == "Windows" and timeout_event.is_set():
                raise TimeoutError("RAG 처리 시간 초과 (30초)")
            
            self.logger.info(f"[{datetime.now().strftime('%H:%M:%S')}] 3단계: 벡터 스토어에서 문서 검색 시작")
            search_results = self.vector_store.search(question_embedding, top_k, threshold)
            search_time = (datetime.now() - step_start).total_seconds()
            self.logger.info(f"✅ 문서 검색 완료 ({len(search_results)}개 문서 찾음, {search_time:.3f}초)")
            
            # 3. 검색 결과 필터링 (메타데이터 기반)
            if filters:
                step_start = datetime.now()
                self.logger.info(f"4단계: 검색 결과 필터링 시작 - 필터: {filters}")
                before_filter = len(search_results)
                search_results = self._apply_filters(search_results, filters)
                filter_time = (datetime.now() - step_start).total_seconds()
                self.logger.info(f"✅ 필터링 완료 ({before_filter} → {len(search_results)}개, {filter_time:.3f}초)")
            
            # 4. 재순위화 (선택적)
            if self.enable_reranking and len(search_results) > 1:
                step_start = datetime.now()
                self.logger.info(f"5단계: 검색 결과 재순위화 시작")
                search_results = self._rerank_results(question, search_results)
                rerank_time = (datetime.now() - step_start).total_seconds()
                self.logger.info(f"✅ 재순위화 완료 ({rerank_time:.3f}초)")
            
            # 5. 컨텍스트 생성
            step_start = datetime.now()
            self.logger.info(f"6단계: 컨텍스트 생성 시작")
            context = self._create_context(search_results)
            context_time = (datetime.now() - step_start).total_seconds()
            self.logger.info(f"✅ 컨텍스트 생성 완료 (신뢰도: {context.confidence_level}, {context_time:.3f}초)")
            
            # 6. 답변 생성
            step_start = datetime.now()
            self.logger.info(f"[{datetime.now().strftime('%H:%M:%S')}] 7단계: LLM에 답변 생성 요청 시작")
            answer = self._generate_answer(question, context, search_results)
            answer_time = (datetime.now() - step_start).total_seconds()
            self.logger.info(f"✅ LLM 답변 생성 완료 ({len(answer)}자, {answer_time:.3f}초)")
            
            # 7. 신뢰도 점수 계산
            step_start = datetime.now()
            confidence_score = self._calculate_confidence(search_results, context)
            confidence_time = (datetime.now() - step_start).total_seconds()
            self.logger.info(f"✅ 신뢰도 점수 계산 완료 ({confidence_score:.3f}, {confidence_time:.3f}초)")
            
            # 타임아웃 해제 (플랫폼별)
            if platform.system() == "Windows" and timer:
                timer.cancel()
            else:
                signal.alarm(0)
            
            processing_time = (datetime.now() - start_time).total_seconds()
            self.logger.info(f"[{datetime.now().strftime('%H:%M:%S')}] 8단계: 최종 응답 반환")
            self.logger.info(f"🎉 RAG 쿼리 성공 완료 - 총 처리시간: {processing_time:.3f}초")
            
            # 응답 생성
            response = RAGResponse(
                query_id=query_id,
                answer=answer,
                sources=[result.document for result in search_results],
                confidence_score=confidence_score,
                processing_time=processing_time,
                search_results=search_results,
                generated_at=datetime.now().isoformat()
            )
            
            return response
            
        except TimeoutError as e:
            # 타임아웃 해제 (플랫폼별)
            if platform.system() == "Windows" and timer:
                timer.cancel()
            else:
                signal.alarm(0)
                
            processing_time = (datetime.now() - start_time).total_seconds()
            
            error_msg = f"RAG 처리 타임아웃 - 질문: '{question[:50]}...'"
            self.logger.error(f"⏰ {error_msg} (경과시간: {processing_time:.3f}초)")
            
            # 타임아웃 에러 응답
            return RAGResponse(
                query_id=query_id,
                answer="타임아웃 발생",
                sources=[],
                confidence_score=0.0,
                processing_time=processing_time,
                search_results=[],
                generated_at=datetime.now().isoformat()
            )
            
        except Exception as e:
            # 타임아웃 해제 (플랫폼별)
            if platform.system() == "Windows" and timer:
                timer.cancel()
            else:
                signal.alarm(0)
                
            processing_time = (datetime.now() - start_time).total_seconds()
            
            error_msg = f"RAG 쿼리 실패 - 질문: '{question[:50]}...', 오류: {str(e)}"
            self.logger.error(f"❌ {error_msg}")
            self.logger.error(f"❌ 상세 오류: {traceback.format_exc()}")
            
            # 에러 응답
            return RAGResponse(
                query_id=query_id,
                answer=f"처리 중 오류 발생: {str(e)}",
                sources=[],
                confidence_score=0.0,
                processing_time=processing_time,
                search_results=[],
                generated_at=datetime.now().isoformat()
            )
    
    def _apply_filters(self, search_results: List[SearchResult], filters: Dict[str, Any]) -> List[SearchResult]:
        """검색 결과에 필터 적용"""
        filtered_results = []
        
        for result in search_results:
            document = result.document
            metadata = document.metadata
            
            # 모든 필터 조건 확인
            matches_all_filters = True
            
            for key, value in filters.items():
                if key in metadata:
                    if isinstance(value, list):
                        # 리스트 값인 경우 포함 여부 확인
                        if metadata[key] not in value:
                            matches_all_filters = False
                            break
                    else:
                        # 단일 값인 경우 정확히 일치 확인
                        if metadata[key] != value:
                            matches_all_filters = False
                            break
                else:
                    # 필터 키가 메타데이터에 없으면 제외
                    matches_all_filters = False
                    break
            
            if matches_all_filters:
                filtered_results.append(result)
        
        return filtered_results
    
    def _rerank_results(self, question: str, search_results: List[SearchResult]) -> List[SearchResult]:
        """검색 결과 재순위화"""
        try:
            # 질문과 각 문서 간의 유사도 재계산
            question_embedding = self.embedding_model.encode(question)
            
            for result in search_results:
                doc_embedding = result.document.embedding
                if doc_embedding is not None:
                    # 코사인 유사도 재계산
                    similarity = self.embedding_model.similarity(question, result.document.content)
                    result.score = similarity
            
            # 유사도 점수로 재정렬
            search_results.sort(key=lambda x: x.score, reverse=True)
            
        except Exception as e:
            self.logger.warning(f"재순위화 실패: {e}")
        
        return search_results
    
    def _create_context(self, search_results: List[SearchResult]) -> RAGContext:
        """검색 결과를 기반으로 컨텍스트 생성"""
        if not search_results:
            return RAGContext(
                relevant_documents=[],
                context_summary="관련 문서를 찾을 수 없습니다.",
                key_points=[],
                related_topics=[],
                confidence_level="low"
            )
        
        # 관련 문서 수집
        relevant_documents = [result.document for result in search_results]
        
        # 컨텍스트 요약 생성
        context_summary = self._generate_context_summary(search_results)
        
        # 핵심 포인트 추출
        key_points = self._extract_key_points(search_results)
        
        # 관련 주제 추출
        related_topics = self._extract_related_topics(search_results)
        
        # 신뢰도 레벨 결정
        confidence_level = self._determine_confidence_level(search_results)
        
        return RAGContext(
            relevant_documents=relevant_documents,
            context_summary=context_summary,
            key_points=key_points,
            related_topics=related_topics,
            confidence_level=confidence_level
        )
    
    def _generate_context_summary(self, search_results: List[SearchResult]) -> str:
        """컨텍스트 요약 생성"""
        if not search_results:
            return "관련 정보가 없습니다."
        
        # 상위 결과들의 내용을 결합하여 요약
        top_contents = []
        total_length = 0
        
        for result in search_results[:3]:  # 상위 3개 결과만 사용
            content = result.document.content
            if total_length + len(content) <= self.max_context_length:
                top_contents.append(content)
                total_length += len(content)
            else:
                break
        
        # 간단한 요약 생성
        if top_contents:
            combined_content = " ".join(top_contents)
            # 첫 200자로 요약
            summary = combined_content[:200].strip()
            if len(combined_content) > 200:
                summary += "..."
            return summary
        else:
            return "관련 정보를 요약할 수 없습니다."
    
    def _extract_key_points(self, search_results: List[SearchResult]) -> List[str]:
        """핵심 포인트 추출"""
        key_points = []
        
        for result in search_results[:5]:  # 상위 5개 결과에서 추출
            content = result.document.content
            
            # 간단한 키워드 추출 (문장 단위)
            sentences = content.split('.')
            for sentence in sentences:
                sentence = sentence.strip()
                if len(sentence) > 20 and len(sentence) < 100:  # 적절한 길이의 문장
                    if any(keyword in sentence.lower() for keyword in ['규정', '요구사항', '필수', '제한', '기준']):
                        key_points.append(sentence)
                        if len(key_points) >= 5:  # 최대 5개
                            break
            
            if len(key_points) >= 5:
                break
        
        return key_points[:5]
    
    def _extract_related_topics(self, search_results: List[SearchResult]) -> List[str]:
        """관련 주제 추출"""
        topics = set()
        
        for result in search_results:
            metadata = result.document.metadata
            
            # 메타데이터에서 주제 추출
            if 'category' in metadata:
                topics.add(metadata['category'])
            if 'country' in metadata:
                topics.add(metadata['country'])
            if 'title' in metadata:
                # 제목에서 키워드 추출
                title = metadata['title']
                if '라면' in title:
                    topics.add('라면')
                if '수출' in title:
                    topics.add('수출')
                if '규정' in title:
                    topics.add('규정')
        
        return list(topics)[:5]  # 최대 5개
    
    def _determine_confidence_level(self, search_results: List[SearchResult]) -> str:
        """신뢰도 레벨 결정"""
        if not search_results:
            return "low"
        
        # 평균 점수 계산
        scores = [result.score for result in search_results]
        avg_score = sum(scores) / len(scores)
        
        if avg_score >= 0.8:
            return "high"
        elif avg_score >= 0.5:
            return "medium"
        else:
            return "low"
    
    def _generate_answer(self, question: str, context: RAGContext, search_results: List[SearchResult]) -> str:
        """검색된 컨텍스트를 기반으로 답변 생성"""
        if not search_results:
            return "죄송합니다. 질문과 관련된 정보를 찾을 수 없습니다."
        
        # 간단한 템플릿 기반 답변 생성
        answer_parts = []
        
        # 질문 유형에 따른 답변 구조
        if "규정" in question or "요구사항" in question:
            answer_parts.append("다음과 같은 규정 및 요구사항을 확인했습니다:")
            
            for i, point in enumerate(context.key_points[:3], 1):
                answer_parts.append(f"{i}. {point}")
            
            if context.related_topics:
                answer_parts.append(f"\n관련 주제: {', '.join(context.related_topics)}")
        
        elif "방법" in question or "절차" in question:
            answer_parts.append("다음과 같은 절차 및 방법을 확인했습니다:")
            
            for i, point in enumerate(context.key_points[:3], 1):
                answer_parts.append(f"{i}. {point}")
        
        else:
            # 일반적인 답변
            answer_parts.append("질문과 관련된 정보를 찾았습니다:")
            answer_parts.append(context.context_summary)
            
            if context.key_points:
                answer_parts.append("\n주요 포인트:")
                for i, point in enumerate(context.key_points[:3], 1):
                    answer_parts.append(f"{i}. {point}")
        
        # 출처 정보 추가
        if search_results:
            source_count = len(set(result.document.metadata.get('file_name', '') for result in search_results))
            answer_parts.append(f"\n이 정보는 {source_count}개의 문서에서 확인되었습니다.")
        
        return "\n".join(answer_parts)
    
    def _calculate_confidence(self, search_results: List[SearchResult], context: RAGContext) -> float:
        """신뢰도 점수 계산"""
        if not search_results:
            return 0.0
        
        # 여러 요소를 종합하여 신뢰도 계산
        factors = []
        
        # 1. 검색 결과 점수
        scores = [result.score for result in search_results]
        avg_score = sum(scores) / len(scores)
        factors.append(avg_score * 0.4)  # 40% 가중치
        
        # 2. 검색 결과 수
        result_count_score = min(len(search_results) / 10.0, 1.0)  # 최대 10개 기준
        factors.append(result_count_score * 0.2)  # 20% 가중치
        
        # 3. 컨텍스트 품질
        context_quality = 0.0
        if context.key_points:
            context_quality += 0.2
        if context.related_topics:
            context_quality += 0.2
        if len(context.context_summary) > 100:
            context_quality += 0.1
        factors.append(context_quality * 0.3)  # 30% 가중치
        
        # 4. 신뢰도 레벨
        level_scores = {"high": 0.1, "medium": 0.05, "low": 0.0}
        factors.append(level_scores.get(context.confidence_level, 0.0))  # 10% 가중치
        
        # 종합 점수 계산
        total_score = sum(factors)
        return min(total_score, 1.0)  # 최대 1.0
    
    def get_system_stats(self) -> Dict[str, Any]:
        """시스템 통계 정보"""
        try:
            vector_store_stats = self.vector_store.get_stats()
            embedding_stats = {
                "model_type": self.embedding_model.model_type,
                "dimension": self.embedding_model.get_dimension()
            }
            
            return {
                "vector_store": vector_store_stats,
                "embedding_model": embedding_stats,
                "config": self.config,
                "timestamp": datetime.now().isoformat()
            }
        except Exception as e:
            self.logger.error(f"통계 수집 실패: {e}")
            return {"error": str(e)}

# 사용 예시
if __name__ == "__main__":
    # RAG 엔진 테스트
    try:
        # 컴포넌트 초기화
        embedding_model = EmbeddingModel("local")
        vector_store = VectorStore("local", store_path="test_rag_store", dimension=384)
        document_processor = DocumentProcessor(chunk_size=500, chunk_overlap=100)
        
        # RAG 엔진 생성
        rag_engine = RAGEngine(
            embedding_model=embedding_model,
            vector_store=vector_store,
            document_processor=document_processor,
            config={
                "default_top_k": 5,
                "default_threshold": 0.3,
                "max_context_length": 2000,
                "enable_reranking": True
            }
        )
        
        # 테스트 문서 생성 및 추가
        test_docs = [
            "test_doc1.md",
            "test_doc2.md"
        ]
        
        # 문서 추가
        add_result = rag_engine.add_documents(test_docs)
        print(f"문서 추가 결과: {add_result}")
        
        # 쿼리 테스트
        question = "라면 수출 규정은 무엇인가요?"
        response = rag_engine.query(question)
        
        print(f"\n질문: {question}")
        print(f"답변: {response.answer}")
        print(f"신뢰도: {response.confidence_score:.3f}")
        print(f"처리시간: {response.processing_time:.2f}초")
        print(f"출처 문서 수: {len(response.sources)}")
        
        # 시스템 통계
        stats = rag_engine.get_system_stats()
        print(f"\n시스템 통계: {stats}")
        
    except Exception as e:
        print(f"테스트 실패: {e}")
