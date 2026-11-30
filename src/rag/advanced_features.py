#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
🚀 KATI RAG 고급 기능 시스템
- 검색 결과 재순위화 (Reranking)
- 하이브리드 검색 (BM25 + 벡터)
- 성능 최적화 및 벤치마크
- 고급 필터링 및 정렬
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple, Any, Union
from dataclasses import dataclass
import logging
import time
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from rank_bm25 import BM25Okapi
import re
from collections import defaultdict
import json

# RAG 시스템 임포트
from .vector_store import VectorStore, SearchResult
from .embedding_model import EmbeddingModel
from .rag_engine import RAGEngine

logger = logging.getLogger(__name__)

@dataclass
class RerankConfig:
    """재순위화 설정"""
    use_reranker: bool = True
    reranker_model: str = "local"  # local, cross-encoder
    reranker_threshold: float = 0.5
    max_rerank_candidates: int = 50
    use_hybrid_search: bool = True
    bm25_weight: float = 0.3
    vector_weight: float = 0.7
    use_metadata_boost: bool = True
    use_freshness_boost: bool = True

@dataclass
class SearchMetrics:
    """검색 성능 메트릭"""
    query_time: float = 0.0
    vector_search_time: float = 0.0
    bm25_search_time: float = 0.0
    rerank_time: float = 0.0
    total_candidates: int = 0
    final_results: int = 0
    cache_hit_rate: float = 0.0

class HybridSearchEngine:
    """하이브리드 검색 엔진 (BM25 + 벡터)"""
    
    def __init__(self, vector_store: VectorStore, embedding_model: EmbeddingModel):
        self.vector_store = vector_store
        self.embedding_model = embedding_model
        self.bm25_index = None
        self.documents_for_bm25 = []
        self.bm25_weights = None
        self.setup_bm25_index()
    
    def setup_bm25_index(self):
        """BM25 인덱스 설정"""
        try:
            # 벡터 저장소에서 모든 문서 가져오기
            all_docs = self.vector_store.get_all_documents()
            
            if not all_docs:
                logger.warning("BM25 인덱스 설정을 위한 문서가 없습니다")
                return
            
            # 문서 텍스트와 메타데이터 준비
            self.documents_for_bm25 = []
            for doc in all_docs:
                # 메타데이터를 포함한 전체 텍스트 구성
                full_text = f"{doc.metadata.get('title', '')} {doc.content}"
                if 'country' in doc.metadata:
                    full_text += f" {doc.metadata['country']}"
                if 'category' in doc.metadata:
                    full_text += f" {doc.metadata['category']}"
                
                self.documents_for_bm25.append({
                    'id': doc.document_id,
                    'text': full_text,
                    'metadata': doc.metadata
                })
            
            # BM25 인덱스 생성
            tokenized_docs = [self._tokenize(doc['text']) for doc in self.documents_for_bm25]
            self.bm25_index = BM25Okapi(tokenized_docs)
            
            # 문서별 가중치 설정
            self.bm25_weights = np.ones(len(self.documents_for_bm25))
            
            logger.info(f"BM25 인덱스 설정 완료: {len(self.documents_for_bm25)}개 문서")
            
        except Exception as e:
            logger.error(f"BM25 인덱스 설정 실패: {e}")
    
    def _tokenize(self, text: str) -> List[str]:
        """텍스트 토큰화"""
        # 간단한 토큰화 (한국어, 영어 모두 지원)
        text = re.sub(r'[^\w\s가-힣]', ' ', text.lower())
        tokens = text.split()
        return [token for token in tokens if len(token) > 1]
    
    def search(self, query: str, top_k: int = 20) -> List[Dict[str, Any]]:
        """BM25 검색"""
        if not self.bm25_index:
            return []
        
        try:
            # 쿼리 토큰화
            query_tokens = self._tokenize(query)
            
            # BM25 점수 계산
            bm25_scores = self.bm25_index.get_scores(query_tokens)
            
            # 상위 결과 선택
            top_indices = np.argsort(bm25_scores)[::-1][:top_k]
            
            results = []
            for idx in top_indices:
                if bm25_scores[idx] > 0:
                    results.append({
                        'document_id': self.documents_for_bm25[idx]['id'],
                        'bm25_score': float(bm25_scores[idx]),
                        'metadata': self.documents_for_bm25[idx]['metadata'],
                        'content': self.documents_for_bm25[idx]['text'][:200] + "..."
                    })
            
            return results
            
        except Exception as e:
            logger.error(f"BM25 검색 실패: {e}")
            return []
    
    def update_index(self, new_documents: List[Dict[str, Any]]):
        """인덱스 업데이트"""
        try:
            # 새 문서 추가
            for doc in new_documents:
                full_text = f"{doc.get('title', '')} {doc.get('content', '')}"
                if 'country' in doc:
                    full_text += f" {doc['country']}"
                if 'category' in doc:
                    full_text += f" {doc['category']}"
                
                self.documents_for_bm25.append({
                    'id': doc.get('document_id', str(len(self.documents_for_bm25))),
                    'text': full_text,
                    'metadata': doc
                })
            
            # BM25 인덱스 재생성
            tokenized_docs = [self._tokenize(doc['text']) for doc in self.documents_for_bm25]
            self.bm25_index = BM25Okapi(tokenized_docs)
            
            logger.info(f"BM25 인덱스 업데이트 완료: {len(self.documents_for_bm25)}개 문서")
            
        except Exception as e:
            logger.error(f"BM25 인덱스 업데이트 실패: {e}")

class Reranker:
    """검색 결과 재순위화"""
    
    def __init__(self, config: RerankConfig):
        self.config = config
        self.cross_encoder = None
        self.setup_cross_encoder()
    
    def setup_cross_encoder(self):
        """Cross-encoder 설정"""
        if self.config.reranker_model == "cross-encoder":
            try:
                from sentence_transformers import CrossEncoder
                self.cross_encoder = CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')
                logger.info("Cross-encoder 설정 완료")
            except ImportError:
                logger.warning("Cross-encoder를 사용할 수 없습니다. 로컬 모델로 대체합니다.")
                self.config.reranker_model = "local"
    
    def rerank(self, 
               query: str, 
               candidates: List[SearchResult], 
               top_k: int = 20) -> List[SearchResult]:
        """검색 결과 재순위화"""
        if not self.config.use_reranker or not candidates:
            return candidates[:top_k]
        
        try:
            start_time = time.time()
            
            if self.config.reranker_model == "cross-encoder" and self.cross_encoder:
                reranked = self._cross_encoder_rerank(query, candidates, top_k)
            else:
                reranked = self._local_rerank(query, candidates, top_k)
            
            rerank_time = time.time() - start_time
            logger.info(f"재순위화 완료: {len(reranked)}개 결과, {rerank_time:.3f}초")
            
            return reranked
            
        except Exception as e:
            logger.error(f"재순위화 실패: {e}")
            return candidates[:top_k]
    
    def _cross_encoder_rerank(self, 
                              query: str, 
                              candidates: List[SearchResult], 
                              top_k: int) -> List[SearchResult]:
        """Cross-encoder를 사용한 재순위화"""
        # 쿼리-문서 쌍 생성
        pairs = [(query, candidate.content) for candidate in candidates]
        
        # Cross-encoder 점수 계산
        scores = self.cross_encoder.predict(pairs)
        
        # 점수와 결과를 함께 정렬
        scored_results = list(zip(candidates, scores))
        scored_results.sort(key=lambda x: x[1], reverse=True)
        
        # 상위 결과 반환
        return [result for result, score in scored_results[:top_k]]
    
    def _local_rerank(self, 
                      query: str, 
                      candidates: List[SearchResult], 
                      top_k: int) -> List[SearchResult]:
        """로컬 모델을 사용한 재순위화"""
        # 쿼리 임베딩
        query_embedding = self._get_query_embedding(query)
        
        # 각 후보에 대한 점수 계산
        scored_results = []
        for candidate in candidates:
            score = self._calculate_rerank_score(query, query_embedding, candidate)
            scored_results.append((candidate, score))
        
        # 점수로 정렬
        scored_results.sort(key=lambda x: x[1], reverse=True)
        
        # 상위 결과 반환
        return [result for result, score in scored_results[:top_k]]
    
    def _get_query_embedding(self, query: str) -> np.ndarray:
        """쿼리 임베딩 생성 (간단한 구현)"""
        # 실제로는 embedding_model을 사용해야 함
        # 여기서는 간단한 TF-IDF 벡터 사용
        vectorizer = TfidfVectorizer(max_features=100)
        query_vector = vectorizer.fit_transform([query]).toarray()[0]
        return query_vector
    
    def _calculate_rerank_score(self, 
                               query: str, 
                               query_embedding: np.ndarray, 
                               candidate: SearchResult) -> float:
        """재순위화 점수 계산"""
        score = 0.0
        
        # 1. 의미적 유사도 (기존 점수 활용)
        score += candidate.similarity_score * 0.4
        
        # 2. 쿼리-내용 매칭 점수
        query_terms = set(query.lower().split())
        content_terms = set(candidate.content.lower().split())
        term_overlap = len(query_terms.intersection(content_terms)) / len(query_terms) if query_terms else 0
        score += term_overlap * 0.3
        
        # 3. 메타데이터 부스트
        if self.config.use_metadata_boost:
            metadata_score = self._calculate_metadata_score(query, candidate.metadata)
            score += metadata_score * 0.2
        
        # 4. 신선도 부스트
        if self.config.use_freshness_boost:
            freshness_score = self._calculate_freshness_score(candidate.metadata)
            score += freshness_score * 0.1
        
        return score
    
    def _calculate_metadata_score(self, query: str, metadata: Dict[str, Any]) -> float:
        """메타데이터 기반 점수 계산"""
        score = 0.0
        
        # 국가 매칭
        if 'country' in metadata:
            country_terms = ['중국', '미국', '한국', '일본', '베트남']
            query_lower = query.lower()
            for term in country_terms:
                if term in query_lower and metadata['country'] == term:
                    score += 0.5
                    break
        
        # 카테고리 매칭
        if 'category' in metadata:
            category_terms = ['규정', '가이드라인', '표준', '절차']
            query_lower = query.lower()
            for term in category_terms:
                if term in query_lower and metadata['category'] == term:
                    score += 0.3
                    break
        
        return score
    
    def _calculate_freshness_score(self, metadata: Dict[str, Any]) -> float:
        """문서 신선도 점수 계산"""
        if 'last_updated' not in metadata:
            return 0.0
        
        try:
            from datetime import datetime
            last_updated = datetime.fromisoformat(metadata['last_updated'].replace('Z', '+00:00'))
            days_old = (datetime.now() - last_updated).days
            
            if days_old < 30:
                return 1.0
            elif days_old < 90:
                return 0.8
            elif days_old < 365:
                return 0.6
            else:
                return 0.4
        except:
            return 0.0

class AdvancedRAGEngine(RAGEngine):
    """고급 RAG 엔진"""
    
    def __init__(self, 
                 embedding_model: EmbeddingModel,
                 vector_store: VectorStore,
                 document_processor: Any,
                 config: RerankConfig = None):
        
        super().__init__(embedding_model, vector_store, document_processor)
        
        self.config = config or RerankConfig()
        self.hybrid_search = HybridSearchEngine(vector_store, embedding_model)
        self.reranker = Reranker(config)
        self.search_cache = {}
        self.performance_metrics = []
    
    def advanced_query(self, 
                      question: str, 
                      filters: Optional[Dict[str, Any]] = None,
                      top_k: int = 20,
                      use_hybrid: bool = True,
                      use_rerank: bool = True) -> Dict[str, Any]:
        """고급 쿼리 실행"""
        start_time = time.time()
        metrics = SearchMetrics()
        
        try:
            # 1. 벡터 검색
            vector_start = time.time()
            vector_results = self.vector_search(question, top_k * 2, filters)
            metrics.vector_search_time = time.time() - vector_start
            metrics.total_candidates = len(vector_results)
            
            # 2. 하이브리드 검색 (선택사항)
            if use_hybrid and self.config.use_hybrid_search:
                bm25_start = time.time()
                bm25_results = self.hybrid_search.search(question, top_k * 2)
                metrics.bm25_search_time = time.time() - bm25_start
                
                # 결과 통합
                combined_results = self._combine_search_results(
                    vector_results, bm25_results, top_k * 2
                )
            else:
                combined_results = vector_results
            
            # 3. 재순위화 (선택사항)
            if use_rerank and self.config.use_reranker:
                rerank_start = time.time()
                final_results = self.reranker.rerank(question, combined_results, top_k)
                metrics.rerank_time = time.time() - rerank_start
            else:
                final_results = combined_results[:top_k]
            
            # 4. 컨텍스트 생성 및 답변 생성
            context = self._generate_context(final_results)
            answer = self._generate_answer(question, context)
            
            # 5. 성능 메트릭 계산
            metrics.query_time = time.time() - start_time
            metrics.final_results = len(final_results)
            
            # 6. 결과 구성
            response = {
                'answer': answer,
                'context': context,
                'sources': [result.metadata for result in final_results],
                'search_metrics': asdict(metrics),
                'confidence_score': self._calculate_confidence(final_results, context)
            }
            
            # 7. 성능 메트릭 저장
            self.performance_metrics.append(asdict(metrics))
            if len(self.performance_metrics) > 1000:  # 최근 1000개만 유지
                self.performance_metrics = self.performance_metrics[-1000:]
            
            return response
            
        except Exception as e:
            logger.error(f"고급 쿼리 실행 실패: {e}")
            metrics.query_time = time.time() - start_time
            return {
                'answer': f"오류가 발생했습니다: {str(e)}",
                'context': [],
                'sources': [],
                'search_metrics': asdict(metrics),
                'confidence_score': 0.0
            }
    
    def _combine_search_results(self, 
                               vector_results: List[SearchResult],
                               bm25_results: List[SearchResult],
                               top_k: int) -> List[SearchResult]:
        """검색 결과 통합"""
        # 결과 ID 매핑
        vector_ids = {result.document_id: result for result in vector_results}
        bm25_ids = {result.document_id: result for result in bm25_results}
        
        # 통합된 결과
        combined = []
        used_ids = set()
        
        # 벡터 검색 결과 우선
        for result in vector_results:
            if result.document_id not in used_ids:
                combined.append(result)
                used_ids.add(result.document_id)
        
        # BM25 결과 추가
        for result in bm25_results:
            if result.document_id not in used_ids and len(combined) < top_k:
                combined.append(result)
                used_ids.add(result.document_id)
        
        return combined[:top_k]
    
    def _generate_context(self, results: List[SearchResult]) -> str:
        """컨텍스트 생성"""
        if not results:
            return ""
        
        # 상위 결과들의 내용을 결합
        context_parts = []
        for i, result in enumerate(results[:5]):  # 상위 5개만 사용
            context_parts.append(f"[{i+1}] {result.content}")
        
        return "\n\n".join(context_parts)
    
    def _generate_answer(self, question: str, context: str) -> str:
        """답변 생성 (간단한 구현)"""
        if not context:
            return "관련 정보를 찾을 수 없습니다."
        
        # 실제로는 LLM을 사용해야 함
        # 여기서는 간단한 템플릿 기반 답변 생성
        answer = f"질문: {question}\n\n"
        answer += "찾은 정보를 바탕으로 다음과 같이 답변드립니다:\n\n"
        answer += context
        
        return answer
    
    def _calculate_confidence(self, results: List[SearchResult], context: str) -> float:
        """신뢰도 점수 계산"""
        if not results:
            return 0.0
        
        # 1. 검색 결과 품질
        avg_similarity = np.mean([result.similarity_score for result in results])
        
        # 2. 결과 수
        result_count_score = min(len(results) / 5.0, 1.0)
        
        # 3. 컨텍스트 길이
        context_length_score = min(len(context) / 1000.0, 1.0)
        
        # 종합 점수
        confidence = (avg_similarity * 0.5 + 
                     result_count_score * 0.3 + 
                     context_length_score * 0.2)
        
        return min(confidence, 1.0)
    
    def get_performance_metrics(self) -> Dict[str, Any]:
        """성능 메트릭 반환"""
        if not self.performance_metrics:
            return {}
        
        df = pd.DataFrame(self.performance_metrics)
        
        metrics = {
            'total_queries': len(df),
            'avg_query_time': df['query_time'].mean(),
            'avg_vector_search_time': df['vector_search_time'].mean(),
            'avg_bm25_search_time': df['bm25_search_time'].mean(),
            'avg_rerank_time': df['rerank_time'].mean(),
            'avg_candidates': df['total_candidates'].mean(),
            'avg_final_results': df['final_results'].mean(),
            'cache_hit_rate': df['cache_hit_rate'].mean()
        }
        
        return metrics
    
    def benchmark_performance(self, test_queries: List[str]) -> Dict[str, Any]:
        """성능 벤치마크 실행"""
        logger.info(f"성능 벤치마크 시작: {len(test_queries)}개 쿼리")
        
        results = []
        for query in test_queries:
            start_time = time.time()
            
            # 벡터 검색만
            vector_start = time.time()
            vector_results = self.vector_search(query, 20)
            vector_time = time.time() - vector_start
            
            # 하이브리드 검색
            hybrid_start = time.time()
            hybrid_results = self.advanced_query(query, use_hybrid=True, use_rerank=False)
            hybrid_time = time.time() - hybrid_start
            
            # 전체 고급 검색
            advanced_start = time.time()
            advanced_results = self.advanced_query(query, use_hybrid=True, use_rerank=True)
            advanced_time = time.time() - advanced_start
            
            results.append({
                'query': query,
                'vector_only_time': vector_time,
                'hybrid_time': hybrid_time,
                'advanced_time': advanced_time,
                'vector_results_count': len(vector_results),
                'hybrid_results_count': len(hybrid_results['sources']),
                'advanced_results_count': len(advanced_results['sources'])
            })
        
        # 통계 계산
        df = pd.DataFrame(results)
        
        benchmark = {
            'total_queries': len(test_queries),
            'avg_vector_time': df['vector_only_time'].mean(),
            'avg_hybrid_time': df['hybrid_time'].mean(),
            'avg_advanced_time': df['advanced_time'].mean(),
            'performance_improvement': {
                'hybrid_vs_vector': (df['vector_only_time'].mean() / df['hybrid_time'].mean() - 1) * 100,
                'advanced_vs_vector': (df['vector_only_time'].mean() / df['advanced_time'].mean() - 1) * 100
            },
            'result_quality': {
                'avg_vector_results': df['vector_results_count'].mean(),
                'avg_hybrid_results': df['hybrid_results_count'].mean(),
                'avg_advanced_results': df['advanced_results_count'].mean()
            }
        }
        
        logger.info("성능 벤치마크 완료")
        return benchmark

# 사용 예시
if __name__ == "__main__":
    # 설정
    config = RerankConfig(
        use_reranker=True,
        use_hybrid_search=True,
        bm25_weight=0.3,
        vector_weight=0.7
    )
    
    # 고급 RAG 엔진 초기화
    from .embedding_model import EmbeddingModel
    from .vector_store import VectorStore
    from .document_processor import DocumentProcessor
    
    embedding_model = EmbeddingModel("local")
    vector_store = VectorStore("local", store_path="kati_vector_store", dimension=384)
    document_processor = DocumentProcessor()
    
    advanced_rag = AdvancedRAGEngine(
        embedding_model=embedding_model,
        vector_store=vector_store,
        document_processor=document_processor,
        config=config
    )
    
    # 테스트 쿼리
    test_query = "중국으로 라면을 수출할 때 필요한 규정은?"
    
    # 고급 검색 실행
    result = advanced_rag.advanced_query(
        test_query,
        use_hybrid=True,
        use_rerank=True,
        top_k=10
    )
    
    print(f"답변: {result['answer']}")
    print(f"신뢰도: {result['confidence_score']:.3f}")
    print(f"검색 시간: {result['search_metrics']['query_time']:.3f}초")
    
    # 성능 메트릭 확인
    metrics = advanced_rag.get_performance_metrics()
    print(f"성능 메트릭: {metrics}")
