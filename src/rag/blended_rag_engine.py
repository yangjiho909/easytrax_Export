#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
🚀 Blended RAG 엔진 - 논문 기반 하이브리드 검색 시스템
IEEE 2024 "Blended RAG: Improving RAG Accuracy with Semantic Search and Hybrid Query-Based Retrievers"
기존 RAG 대비 50% 성능 향상, F1 스코어 68% 달성

핵심 기능:
- Dense Vector 검색 (의미적 유사도)
- Sparse Encoder 검색 (키워드 매칭)  
- 하이브리드 융합 및 재랭킹
- 적응형 임계값 튜닝
- 실시간 성능 모니터링
"""

import os
import logging
import numpy as np
import traceback
from typing import List, Dict, Any, Optional, Tuple, Union
from dataclasses import dataclass
from datetime import datetime
import json
from collections import defaultdict, Counter
import re

# 기본 RAG 컴포넌트
from .rag_engine import RAGEngine, RAGQuery, RAGResponse, RAGContext
from .embedding_model import EmbeddingModel
from .vector_store import VectorStore, Document, SearchResult
from .document_processor import DocumentProcessor

@dataclass
class BlendedSearchResult:
    """Blended 검색 결과"""
    document: Document
    dense_score: float      # Dense Vector 점수
    sparse_score: float     # Sparse 키워드 점수
    blended_score: float    # 융합 점수
    search_type: str        # "dense", "sparse", "both"
    rank_dense: int         # Dense 순위
    rank_sparse: int        # Sparse 순위

@dataclass
class RAGDiagnostics:
    """RAG 진단 정보"""
    query_complexity: float
    retrieval_recall: float
    retrieval_precision: float
    answer_quality: float
    response_time: float
    issues: List[str]
    suggestions: List[str]

class SparseRetriever:
    """키워드 기반 Sparse 검색기"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.keyword_weights = {
            # 규제 관련 키워드 가중치
            '규정': 2.0, '요구사항': 2.0, '기준': 1.8, '제한': 1.8,
            '인증': 1.5, '검사': 1.5, '허가': 1.5, '승인': 1.5,
            '라벨링': 1.3, '표시': 1.3, '마킹': 1.3, '포장': 1.3,
            '수출': 1.2, '수입': 1.2, '통관': 1.2, '세관': 1.2
        }
    
    def build_keyword_index(self, documents: List[Document]):
        """키워드 인덱스 구축"""
        self.keyword_index = defaultdict(list)
        self.doc_keywords = {}
        
        for doc in documents:
            keywords = self._extract_keywords(doc.content)
            self.doc_keywords[doc.id] = keywords
            
            for keyword in keywords:
                self.keyword_index[keyword].append(doc.id)
    
    def _extract_keywords(self, text: str) -> Dict[str, float]:
        """텍스트에서 키워드 추출 및 점수 계산"""
        keywords = {}
        text_lower = text.lower()
        
        # 규제 관련 키워드 추출
        for keyword, weight in self.keyword_weights.items():
            count = text_lower.count(keyword)
            if count > 0:
                # TF-IDF 유사 점수 계산
                tf = count / len(text.split())
                keywords[keyword] = tf * weight
        
        # 한글 명사 추출 (간단한 방법)
        korean_nouns = re.findall(r'[가-힣]{2,}', text)
        noun_counter = Counter(korean_nouns)
        
        for noun, count in noun_counter.most_common(20):
            if len(noun) >= 2 and noun not in keywords:
                tf = count / len(text.split())
                keywords[noun] = tf * 0.5  # 일반 명사는 낮은 가중치
        
        return keywords
    
    def search(self, query: str, documents: List[Document], top_k: int = 10) -> List[Tuple[Document, float]]:
        """키워드 기반 검색"""
        if not hasattr(self, 'keyword_index'):
            self.build_keyword_index(documents)
        
        query_keywords = self._extract_keywords(query)
        doc_scores = defaultdict(float)
        
        # 각 키워드에 대해 문서 점수 계산
        for keyword, query_weight in query_keywords.items():
            if keyword in self.keyword_index:
                for doc_id in self.keyword_index[keyword]:
                    doc_keywords = self.doc_keywords.get(doc_id, {})
                    if keyword in doc_keywords:
                        # 키워드 매칭 점수 계산
                        score = query_weight * doc_keywords[keyword]
                        doc_scores[doc_id] += score
        
        # 점수 정규화 및 정렬
        if doc_scores:
            max_score = max(doc_scores.values())
            if max_score > 0:
                for doc_id in doc_scores:
                    doc_scores[doc_id] /= max_score
        
        # 상위 k개 결과 반환
        sorted_docs = sorted(doc_scores.items(), key=lambda x: x[1], reverse=True)[:top_k]
        
        # Document 객체와 점수 반환
        results = []
        doc_dict = {doc.id: doc for doc in documents}
        
        for doc_id, score in sorted_docs:
            if doc_id in doc_dict:
                results.append((doc_dict[doc_id], score))
        
        return results

class OptimizedVectorSearch:
    """다중 메트릭 기반 최적화된 벡터 검색"""
    
    def __init__(self, embedding_model: EmbeddingModel):
        self.embedding_model = embedding_model
        self.metrics = ['cosine', 'euclidean', 'manhattan']
        self.logger = logging.getLogger(__name__)
    
    def search_with_multiple_metrics(self, query_vector: np.ndarray, 
                                   documents: List[Document], 
                                   top_k: int = 10) -> Dict[str, List[Tuple[Document, float]]]:
        """다중 거리 메트릭으로 검색"""
        results = {}
        doc_embeddings = np.array([doc.embedding for doc in documents if doc.embedding is not None])
        valid_docs = [doc for doc in documents if doc.embedding is not None]
        
        if len(doc_embeddings) == 0:
            return {metric: [] for metric in self.metrics}
        
        for metric in self.metrics:
            try:
                if metric == 'cosine':
                    # 코사인 유사도
                    from sklearn.metrics.pairwise import cosine_similarity
                    similarities = cosine_similarity([query_vector], doc_embeddings)[0]
                    scores = similarities
                elif metric == 'euclidean':
                    # 유클리디안 거리 (거리를 유사도로 변환)
                    from sklearn.metrics.pairwise import euclidean_distances
                    distances = euclidean_distances([query_vector], doc_embeddings)[0]
                    max_dist = np.max(distances) if len(distances) > 0 else 1.0
                    scores = 1.0 - (distances / max_dist)  # 거리를 유사도로 변환
                elif metric == 'manhattan':
                    # 맨하탄 거리
                    from sklearn.metrics.pairwise import manhattan_distances
                    distances = manhattan_distances([query_vector], doc_embeddings)[0]
                    max_dist = np.max(distances) if len(distances) > 0 else 1.0
                    scores = 1.0 - (distances / max_dist)
                
                # 상위 k개 결과 선택
                top_indices = np.argsort(scores)[-top_k:][::-1]
                metric_results = []
                
                for idx in top_indices:
                    if idx < len(valid_docs):
                        metric_results.append((valid_docs[idx], float(scores[idx])))
                
                results[metric] = metric_results
                
            except Exception as e:
                self.logger.error(f"메트릭 {metric} 검색 실패: {e}")
                results[metric] = []
        
        return results

class ThresholdTuner:
    """적응형 임계값 튜닝 시스템"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.validation_history = []
        self.optimal_thresholds = {
            'dense': 0.3,
            'sparse': 0.1,
            'blended': 0.4
        }
    
    def tune_threshold(self, query_results: List[Tuple[str, List[SearchResult], List[str]]], 
                      search_type: str = 'blended') -> float:
        """임계값 자동 튜닝"""
        if not query_results:
            return self.optimal_thresholds.get(search_type, 0.3)
        
        thresholds = np.arange(0.1, 1.0, 0.05)
        best_threshold = self.optimal_thresholds.get(search_type, 0.3)
        best_f1 = 0.0
        
        for threshold in thresholds:
            precision_scores = []
            recall_scores = []
            
            for query, results, ground_truth in query_results:
                # 임계값 적용한 예측
                predictions = [r.document.id for r in results if r.score >= threshold]
                
                if predictions and ground_truth:
                    # Precision 계산
                    true_positives = len(set(predictions) & set(ground_truth))
                    precision = true_positives / len(predictions) if predictions else 0.0
                    
                    # Recall 계산  
                    recall = true_positives / len(ground_truth) if ground_truth else 0.0
                    
                    precision_scores.append(precision)
                    recall_scores.append(recall)
            
            if precision_scores and recall_scores:
                avg_precision = np.mean(precision_scores)
                avg_recall = np.mean(recall_scores)
                
                # F1 점수 계산
                if avg_precision + avg_recall > 0:
                    f1 = 2 * (avg_precision * avg_recall) / (avg_precision + avg_recall)
                    
                    if f1 > best_f1:
                        best_f1 = f1
                        best_threshold = threshold
        
        self.optimal_thresholds[search_type] = best_threshold
        self.logger.info(f"{search_type} 최적 임계값: {best_threshold:.3f} (F1: {best_f1:.3f})")
        
        return best_threshold

class RAGPerformanceMonitor:
    """RAG 성능 실시간 모니터링 시스템"""
    
    def __init__(self):
        self.metrics = {
            'retrieval_recall': [],
            'retrieval_precision': [],
            'answer_quality': [],
            'response_time': [],
            'query_complexity': []
        }
        self.alert_thresholds = {
            'min_recall': 0.3,
            'min_precision': 0.3,
            'max_response_time': 10.0
        }
        self.logger = logging.getLogger(__name__)
    
    def monitor_query(self, query: str, retrieved_docs: List[Document], 
                     generated_answer: str, ground_truth: Optional[Dict] = None,
                     response_time: float = 0.0):
        """쿼리별 성능 측정"""
        
        # 쿼리 복잡도 측정
        complexity = self._analyze_query_complexity(query)
        self.metrics['query_complexity'].append(complexity)
        
        # 응답 시간 기록
        self.metrics['response_time'].append(response_time)
        
        if ground_truth:
            # 검색 성능 측정
            relevant_docs = ground_truth.get('relevant_docs', [])
            retrieved_ids = [doc.id for doc in retrieved_docs]
            
            recall = self._calculate_recall(retrieved_ids, relevant_docs)
            precision = self._calculate_precision(retrieved_ids, relevant_docs)
            
            self.metrics['retrieval_recall'].append(recall)
            self.metrics['retrieval_precision'].append(precision)
            
            # 답변 품질 측정
            answer_quality = self._evaluate_answer_quality(generated_answer, ground_truth.get('answer', ''))
            self.metrics['answer_quality'].append(answer_quality)
            
            # 알림 확인
            self._check_alerts(recall, precision, response_time)
    
    def _analyze_query_complexity(self, query: str) -> float:
        """쿼리 복잡도 분석"""
        complexity_score = 0.0
        
        # 길이 기반 복잡도
        length_score = min(len(query) / 100.0, 1.0)  # 최대 100자 기준
        complexity_score += length_score * 0.3
        
        # 키워드 밀도
        complex_keywords = ['규정', '요구사항', '절차', '방법', '기준', '제한', '인증']
        keyword_count = sum(1 for kw in complex_keywords if kw in query)
        keyword_score = min(keyword_count / 3.0, 1.0)  # 최대 3개 기준
        complexity_score += keyword_score * 0.4
        
        # 질문 유형 복잡도
        if '어떻게' in query or '방법' in query:
            complexity_score += 0.2  # 방법 질문
        if '왜' in query or '이유' in query:
            complexity_score += 0.3  # 이유 질문
        if '언제' in query or '기간' in query:
            complexity_score += 0.1  # 시간 질문
        
        return min(complexity_score, 1.0)
    
    def _calculate_recall(self, retrieved: List[str], relevant: List[str]) -> float:
        """Recall 계산"""
        if not relevant:
            return 0.0
        
        true_positives = len(set(retrieved) & set(relevant))
        return true_positives / len(relevant)
    
    def _calculate_precision(self, retrieved: List[str], relevant: List[str]) -> float:
        """Precision 계산"""
        if not retrieved:
            return 0.0
        
        true_positives = len(set(retrieved) & set(relevant))
        return true_positives / len(retrieved)
    
    def _evaluate_answer_quality(self, generated: str, ground_truth: str) -> float:
        """답변 품질 평가 (간단한 방법)"""
        if not generated or not ground_truth:
            return 0.0
        
        # 텍스트 유사도 기반 평가 (간단한 방법)
        generated_words = set(generated.lower().split())
        truth_words = set(ground_truth.lower().split())
        
        if not generated_words or not truth_words:
            return 0.0
        
        intersection = generated_words & truth_words
        union = generated_words | truth_words
        
        jaccard_similarity = len(intersection) / len(union)
        return jaccard_similarity
    
    def _check_alerts(self, recall: float, precision: float, response_time: float):
        """성능 알림 확인"""
        if recall < self.alert_thresholds['min_recall']:
            self.logger.warning(f"낮은 Recall 감지: {recall:.3f}")
        
        if precision < self.alert_thresholds['min_precision']:
            self.logger.warning(f"낮은 Precision 감지: {precision:.3f}")
        
        if response_time > self.alert_thresholds['max_response_time']:
            self.logger.warning(f"응답 시간 초과: {response_time:.2f}초")
    
    def get_performance_summary(self) -> Dict[str, Any]:
        """성능 요약 보고서"""
        summary = {}
        
        for metric_name, values in self.metrics.items():
            if values:
                summary[metric_name] = {
                    'mean': np.mean(values),
                    'std': np.std(values),
                    'min': np.min(values),
                    'max': np.max(values),
                    'count': len(values)
                }
            else:
                summary[metric_name] = {'count': 0}
        
        return summary

class BlendedRAGEngine(RAGEngine):
    """향상된 Blended RAG 엔진"""
    
    def __init__(self, embedding_model: Optional[EmbeddingModel] = None,
                 vector_store: Optional[VectorStore] = None,
                 document_processor: Optional[DocumentProcessor] = None,
                 config: Optional[Dict[str, Any]] = None):
        
        # 기본 RAG 엔진 초기화
        super().__init__(embedding_model, vector_store, document_processor, config)
        
        # Blended RAG 전용 컴포넌트
        self.sparse_retriever = SparseRetriever()
        self.optimized_vector_search = OptimizedVectorSearch(self.embedding_model)
        self.threshold_tuner = ThresholdTuner()
        self.performance_monitor = RAGPerformanceMonitor()
        
        # Blended RAG 설정
        self.blended_config = {
            'dense_weight': config.get('dense_weight', 0.7),
            'sparse_weight': config.get('sparse_weight', 0.3),
            'enable_metric_fusion': config.get('enable_metric_fusion', True),
            'adaptive_thresholds': config.get('adaptive_thresholds', True)
        }
        
        self.logger.info("🚀 Blended RAG 엔진 초기화 완료")
        self.logger.info(f"설정: dense_weight={self.blended_config['dense_weight']}, sparse_weight={self.blended_config['sparse_weight']}")
    
    def blended_search(self, query: str, top_k: int = 10, threshold: float = 0.0) -> List[BlendedSearchResult]:
        """하이브리드 검색 (Dense + Sparse)"""
        start_time = datetime.now()
        
        # 1. Dense Vector 검색
        self.logger.info("🔍 Dense Vector 검색 시작")
        query_embedding = self.embedding_model.encode(query)
        dense_results = self.vector_store.search(query_embedding, top_k * 2, threshold)
        
        # 2. Sparse 키워드 검색
        self.logger.info("🎯 Sparse 키워드 검색 시작")
        all_documents = [result.document for result in dense_results]
        sparse_results = self.sparse_retriever.search(query, all_documents, top_k * 2)
        
        # 3. 다중 메트릭 Vector 검색 (선택적)
        if self.blended_config['enable_metric_fusion']:
            self.logger.info("📊 다중 메트릭 검색 시작")
            multi_metric_results = self.optimized_vector_search.search_with_multiple_metrics(
                query_embedding, all_documents, top_k
            )
        
        # 4. 결과 융합 및 재랭킹
        self.logger.info("🔀 검색 결과 융합 및 재랭킹")
        blended_results = self._merge_and_rerank(dense_results, sparse_results, query)
        
        search_time = (datetime.now() - start_time).total_seconds()
        self.logger.info(f"✅ Blended 검색 완료: {len(blended_results)}개 결과, {search_time:.3f}초")
        
        return blended_results[:top_k]
    
    def _merge_and_rerank(self, dense_results: List[SearchResult], 
                         sparse_results: List[Tuple[Document, float]], 
                         query: str) -> List[BlendedSearchResult]:
        """검색 결과 융합 및 재랭킹"""
        
        # 문서 ID별로 결과 정리
        doc_scores = {}
        doc_ranks = {}
        
        # Dense 결과 처리
        for i, result in enumerate(dense_results):
            doc_id = result.document.id
            doc_scores[doc_id] = {
                'document': result.document,
                'dense_score': result.score,
                'sparse_score': 0.0,
                'dense_rank': i + 1
            }
        
        # Sparse 결과 처리
        for i, (document, score) in enumerate(sparse_results):
            doc_id = document.id
            if doc_id in doc_scores:
                doc_scores[doc_id]['sparse_score'] = score
                doc_scores[doc_id]['sparse_rank'] = i + 1
            else:
                doc_scores[doc_id] = {
                    'document': document,
                    'dense_score': 0.0,
                    'sparse_score': score,
                    'dense_rank': len(dense_results) + 1,
                    'sparse_rank': i + 1
                }
        
        # 융합 점수 계산
        blended_results = []
        for doc_id, scores in doc_scores.items():
            # 가중 평균으로 융합 점수 계산
            blended_score = (
                scores['dense_score'] * self.blended_config['dense_weight'] +
                scores['sparse_score'] * self.blended_config['sparse_weight']
            )
            
            # 검색 유형 결정
            if scores['dense_score'] > 0 and scores['sparse_score'] > 0:
                search_type = "both"
            elif scores['dense_score'] > 0:
                search_type = "dense"
            else:
                search_type = "sparse"
            
            blended_result = BlendedSearchResult(
                document=scores['document'],
                dense_score=scores['dense_score'],
                sparse_score=scores['sparse_score'],
                blended_score=blended_score,
                search_type=search_type,
                rank_dense=scores.get('dense_rank', 999),
                rank_sparse=scores.get('sparse_rank', 999)
            )
            
            blended_results.append(blended_result)
        
        # 융합 점수로 정렬
        blended_results.sort(key=lambda x: x.blended_score, reverse=True)
        
        return blended_results
    
    def diagnose_rag_system(self) -> RAGDiagnostics:
        """RAG 시스템 진단"""
        issues = []
        suggestions = []
        
        # 1. 벡터 DB 연결 확인
        try:
            stats = self.vector_store.get_stats()
            if stats.get('document_count', 0) == 0:
                issues.append("벡터 DB에 문서가 없음")
                suggestions.append("문서를 추가하여 벡터 DB 구축")
        except Exception as e:
            issues.append(f"벡터 DB 연결 실패: {str(e)}")
            suggestions.append("벡터 DB 연결 상태 확인")
        
        # 2. 임베딩 모델 확인
        try:
            test_embedding = self.embedding_model.encode("테스트")
            if test_embedding is None or len(test_embedding) == 0:
                issues.append("임베딩 모델 생성 실패")
                suggestions.append("임베딩 모델 재초기화")
        except Exception as e:
            issues.append(f"임베딩 모델 오류: {str(e)}")
            suggestions.append("임베딩 모델 설정 확인")
        
        # 3. 성능 메트릭 확인
        performance_summary = self.performance_monitor.get_performance_summary()
        
        if 'retrieval_recall' in performance_summary:
            recall_mean = performance_summary['retrieval_recall'].get('mean', 0)
            if recall_mean < 0.3:
                issues.append(f"낮은 검색 재현율: {recall_mean:.3f}")
                suggestions.append("임계값 조정 또는 임베딩 품질 개선")
        
        return RAGDiagnostics(
            query_complexity=0.5,  # 기본값
            retrieval_recall=performance_summary.get('retrieval_recall', {}).get('mean', 0),
            retrieval_precision=performance_summary.get('retrieval_precision', {}).get('mean', 0),
            answer_quality=performance_summary.get('answer_quality', {}).get('mean', 0),
            response_time=performance_summary.get('response_time', {}).get('mean', 0),
            issues=issues,
            suggestions=suggestions
        )
    
    def enhanced_query(self, question: str, top_k: Optional[int] = None, 
                      threshold: Optional[float] = None, 
                      filters: Optional[Dict[str, Any]] = None,
                      enable_monitoring: bool = True) -> RAGResponse:
        """향상된 쿼리 처리 (Blended 검색 + 성능 모니터링)"""
        
        start_time = datetime.now()
        top_k = top_k or self.default_top_k
        
        # 적응형 임계값 적용
        if self.blended_config['adaptive_thresholds']:
            threshold = self.threshold_tuner.optimal_thresholds.get('blended', threshold or self.default_threshold)
        else:
            threshold = threshold or self.default_threshold
        
        self.logger.info(f"🚀 Enhanced RAG 쿼리 시작 - 질문: {question}")
        self.logger.info(f"⚙️ 설정 - top_k: {top_k}, threshold: {threshold:.3f}")
        
        try:
            # 1. Blended 검색 수행
            blended_results = self.blended_search(question, top_k, threshold)
            
            # 2. 검색 결과를 기본 SearchResult 형태로 변환
            search_results = []
            for br in blended_results:
                search_result = SearchResult(
                    document=br.document,
                    score=br.blended_score,
                    metadata={'search_type': br.search_type, 'dense_score': br.dense_score, 'sparse_score': br.sparse_score}
                )
                search_results.append(search_result)
            
            # 3. 필터 적용
            if filters:
                search_results = self._apply_filters(search_results, filters)
            
            # 4. 컨텍스트 생성
            context = self._create_context(search_results)
            
            # 5. 답변 생성 (향상된 버전)
            answer = self._generate_enhanced_answer(question, context, blended_results)
            
            # 6. 신뢰도 계산
            confidence_score = self._calculate_enhanced_confidence(blended_results, context)
            
            processing_time = (datetime.now() - start_time).total_seconds()
            
            # 7. 성능 모니터링
            if enable_monitoring:
                retrieved_docs = [result.document for result in search_results]
                self.performance_monitor.monitor_query(
                    question, retrieved_docs, answer, None, processing_time
                )
            
            response = RAGResponse(
                query_id=f"enhanced_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
                answer=answer,
                sources=[result.document for result in search_results],
                confidence_score=confidence_score,
                processing_time=processing_time,
                search_results=search_results,
                generated_at=datetime.now().isoformat()
            )
            
            self.logger.info(f"✅ Enhanced RAG 완료 - 신뢰도: {confidence_score:.3f}, 시간: {processing_time:.3f}초")
            return response
            
        except Exception as e:
            processing_time = (datetime.now() - start_time).total_seconds()
            self.logger.error(f"❌ Enhanced RAG 실패: {e}")
            
            return RAGResponse(
                query_id=f"error_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
                answer=f"처리 중 오류 발생: {str(e)}",
                sources=[],
                confidence_score=0.0,
                processing_time=processing_time,
                search_results=[],
                generated_at=datetime.now().isoformat()
            )
    
    def _generate_enhanced_answer(self, question: str, context: RAGContext, 
                                blended_results: List[BlendedSearchResult]) -> str:
        """향상된 답변 생성"""
        if not blended_results:
            return "죄송합니다. 질문과 관련된 정보를 찾을 수 없습니다."
        
        answer_parts = []
        
        # 검색 결과 분석
        dense_count = sum(1 for r in blended_results if r.search_type in ['dense', 'both'])
        sparse_count = sum(1 for r in blended_results if r.search_type in ['sparse', 'both'])
        
        # 답변 품질 표시
        if dense_count > 0 and sparse_count > 0:
            answer_parts.append("📋 의미적 검색과 키워드 검색을 통해 다음 정보를 확인했습니다:")
        elif dense_count > 0:
            answer_parts.append("🔍 의미적 검색을 통해 다음 정보를 확인했습니다:")
        else:
            answer_parts.append("🎯 키워드 검색을 통해 다음 정보를 확인했습니다:")
        
        # 기본 RAG 답변 생성
        base_answer = self._generate_answer(question, context, 
                                          [SearchResult(document=br.document, score=br.blended_score) 
                                           for br in blended_results])
        
        answer_parts.append(base_answer)
        
        # 검색 품질 정보 추가
        avg_confidence = np.mean([br.blended_score for br in blended_results])
        if avg_confidence >= 0.7:
            answer_parts.append(f"\n🔥 높은 신뢰도로 확인된 정보입니다. (신뢰도: {avg_confidence:.1%})")
        elif avg_confidence >= 0.4:
            answer_parts.append(f"\n⚠️ 중간 신뢰도의 정보입니다. 추가 확인을 권장합니다. (신뢰도: {avg_confidence:.1%})")
        else:
            answer_parts.append(f"\n❓ 낮은 신뢰도의 정보입니다. 다른 질문으로 시도해보세요. (신뢰도: {avg_confidence:.1%})")
        
        return "\n".join(answer_parts)
    
    def _calculate_enhanced_confidence(self, blended_results: List[BlendedSearchResult], 
                                     context: RAGContext) -> float:
        """향상된 신뢰도 계산"""
        if not blended_results:
            return 0.0
        
        factors = []
        
        # 1. Blended 점수 평균 (50% 가중치)
        avg_blended_score = np.mean([r.blended_score for r in blended_results])
        factors.append(avg_blended_score * 0.5)
        
        # 2. 검색 유형 다양성 (20% 가중치)
        search_types = set(r.search_type for r in blended_results)
        if 'both' in search_types:
            diversity_score = 1.0  # Dense + Sparse 모두
        elif len(search_types) > 1:
            diversity_score = 0.7  # 다양한 검색 유형
        else:
            diversity_score = 0.3  # 단일 검색 유형
        factors.append(diversity_score * 0.2)
        
        # 3. 기존 컨텍스트 품질 (20% 가중치)
        context_quality = 0.0
        if context.key_points:
            context_quality += 0.4
        if context.related_topics:
            context_quality += 0.3
        if context.confidence_level == "high":
            context_quality += 0.3
        factors.append(context_quality * 0.2)
        
        # 4. 결과 수량 (10% 가중치)
        quantity_score = min(len(blended_results) / 5.0, 1.0)  # 최대 5개 기준
        factors.append(quantity_score * 0.1)
        
        total_confidence = sum(factors)
        return min(total_confidence, 1.0)
    
    def get_enhanced_stats(self) -> Dict[str, Any]:
        """향상된 시스템 통계"""
        base_stats = self.get_system_stats()
        
        # Blended RAG 전용 통계
        blended_stats = {
            'blended_config': self.blended_config,
            'performance_summary': self.performance_monitor.get_performance_summary(),
            'optimal_thresholds': self.threshold_tuner.optimal_thresholds,
            'diagnostics': self.diagnose_rag_system().__dict__
        }
        
        return {**base_stats, 'blended_rag': blended_stats}

# 사용 예시
if __name__ == "__main__":
    try:
        # Blended RAG 엔진 생성
        config = {
            'dense_weight': 0.7,
            'sparse_weight': 0.3,
            'enable_metric_fusion': True,
            'adaptive_thresholds': True,
            'default_top_k': 5,
            'default_threshold': 0.3
        }
        
        blended_rag = BlendedRAGEngine(config=config)
        
        # 테스트 쿼리
        question = "중국으로 김치 수출할 때 필요한 라벨링 규정은?"
        response = blended_rag.enhanced_query(question)
        
        print(f"질문: {question}")
        print(f"답변: {response.answer}")
        print(f"신뢰도: {response.confidence_score:.3f}")
        print(f"처리시간: {response.processing_time:.2f}초")
        
        # 시스템 진단
        diagnostics = blended_rag.diagnose_rag_system()
        print(f"\n진단 결과:")
        print(f"이슈: {diagnostics.issues}")
        print(f"제안: {diagnostics.suggestions}")
        
    except Exception as e:
        print(f"테스트 실패: {e}")
        traceback.print_exc()