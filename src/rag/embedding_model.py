#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
🔤 임베딩 모델 관리 시스템
- 다양한 임베딩 모델 지원 (로컬/클라우드)
- 텍스트를 벡터로 변환
- 모델 캐싱 및 성능 최적화
"""

import os
import logging
import numpy as np
from typing import List, Optional, Union, Dict, Any
from abc import ABC, abstractmethod
import hashlib
import pickle
import time

# 로컬 임베딩 모델
try:
    import sentence_transformers
    from sentence_transformers import SentenceTransformer
    LOCAL_EMBEDDINGS_AVAILABLE = True
except ImportError:
    LOCAL_EMBEDDINGS_AVAILABLE = False

# OpenAI 임베딩 (선택적)
try:
    import openai
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False

# Cohere 임베딩 (선택적)
try:
    import cohere
    COHERE_AVAILABLE = True
except ImportError:
    COHERE_AVAILABLE = False

class BaseEmbeddingModel(ABC):
    """임베딩 모델 기본 클래스"""
    
    @abstractmethod
    def encode(self, texts: List[str]) -> np.ndarray:
        """텍스트를 벡터로 인코딩"""
        pass
    
    @abstractmethod
    def encode_single(self, text: str) -> np.ndarray:
        """단일 텍스트를 벡터로 인코딩"""
        pass
    
    @abstractmethod
    def get_dimension(self) -> int:
        """임베딩 차원 반환"""
        pass

class LocalEmbeddingModel(BaseEmbeddingModel):
    """로컬 임베딩 모델 (SentenceTransformers)"""
    
    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2"):
        if not LOCAL_EMBEDDINGS_AVAILABLE:
            raise ImportError("sentence-transformers가 설치되지 않았습니다.")
        
        self.model_name = model_name
        self.model = SentenceTransformer(model_name)
        self.dimension = self.model.get_sentence_embedding_dimension()
        
        # 캐시 설정
        self.cache_dir = "cache/embeddings"
        os.makedirs(self.cache_dir, exist_ok=True)
        self.cache = {}
        
        logging.info(f"로컬 임베딩 모델 로드 완료: {model_name} (차원: {self.dimension})")
    
    def encode(self, texts: List[str]) -> np.ndarray:
        """텍스트 리스트를 벡터로 인코딩"""
        # 캐시 확인
        cache_key = self._get_cache_key(texts)
        if cache_key in self.cache:
            return self.cache[cache_key]
        
        # 임베딩 생성
        embeddings = self.model.encode(texts, convert_to_numpy=True)
        
        # 캐시 저장
        self.cache[cache_key] = embeddings
        
        return embeddings
    
    def encode_single(self, text: str) -> np.ndarray:
        """단일 텍스트를 벡터로 인코딩"""
        return self.encode([text])[0]
    
    def get_dimension(self) -> int:
        """임베딩 차원 반환"""
        return self.dimension
    
    def _get_cache_key(self, texts: List[str]) -> str:
        """캐시 키 생성"""
        text_hash = hashlib.md5(" ".join(texts).encode()).hexdigest()
        return f"{self.model_name}_{text_hash}"

class OpenAIEmbeddingModel(BaseEmbeddingModel):
    """OpenAI 임베딩 모델"""
    
    def __init__(self, api_key: Optional[str] = None, model: str = "text-embedding-ada-002"):
        if not OPENAI_AVAILABLE:
            raise ImportError("openai가 설치되지 않았습니다.")
        
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError("OpenAI API 키가 필요합니다.")
        
        self.model = model
        self.client = openai.OpenAI(api_key=self.api_key)
        self.dimension = 1536 if model == "text-embedding-ada-002" else 3072
        
        logging.info(f"OpenAI 임베딩 모델 초기화 완료: {model}")
    
    def encode(self, texts: List[str]) -> np.ndarray:
        """텍스트 리스트를 벡터로 인코딩"""
        try:
            response = self.client.embeddings.create(
                input=texts,
                model=self.model
            )
            embeddings = [data.embedding for data in response.data]
            return np.array(embeddings)
        except Exception as e:
            logging.error(f"OpenAI 임베딩 생성 실패: {e}")
            raise
    
    def encode_single(self, text: str) -> np.ndarray:
        """단일 텍스트를 벡터로 인코딩"""
        return self.encode([text])[0]
    
    def get_dimension(self) -> int:
        """임베딩 차원 반환"""
        return self.dimension

class CohereEmbeddingModel(BaseEmbeddingModel):
    """Cohere 임베딩 모델"""
    
    def __init__(self, api_key: Optional[str] = None, model: str = "embed-english-v3.0"):
        if not COHERE_AVAILABLE:
            raise ImportError("cohere가 설치되지 않았습니다.")
        
        self.api_key = api_key or os.getenv("COHERE_API_KEY")
        if not self.api_key:
            raise ValueError("Cohere API 키가 필요합니다.")
        
        self.model = model
        self.client = cohere.Client(self.api_key)
        self.dimension = 1024  # Cohere 기본 차원
        
        logging.info(f"Cohere 임베딩 모델 초기화 완료: {model}")
    
    def encode(self, texts: List[str]) -> np.ndarray:
        """텍스트 리스트를 벡터로 인코딩"""
        try:
            response = self.client.embed(
                texts=texts,
                model=self.model,
                input_type="search_document"
            )
            embeddings = response.embeddings
            return np.array(embeddings)
        except Exception as e:
            logging.error(f"Cohere 임베딩 생성 실패: {e}")
            raise
    
    def encode_single(self, text: str) -> np.ndarray:
        """단일 텍스트를 벡터로 인코딩"""
        return self.encode([text])[0]
    
    def get_dimension(self) -> int:
        """임베딩 차원 반환"""
        return self.dimension

class EmbeddingModel:
    """임베딩 모델 통합 관리 클래스"""
    
    def __init__(self, model_type: str = "local", **kwargs):
        """
        임베딩 모델 초기화
        
        Args:
            model_type: "local", "openai", "cohere" 중 선택
            **kwargs: 각 모델별 설정 파라미터
        """
        self.model_type = model_type
        self.model = self._create_model(model_type, **kwargs)
        
        logging.info(f"임베딩 모델 초기화 완료: {model_type}")
    
    def _create_model(self, model_type: str, **kwargs) -> BaseEmbeddingModel:
        """모델 타입에 따른 임베딩 모델 생성"""
        if model_type == "local":
            return LocalEmbeddingModel(**kwargs)
        elif model_type == "openai":
            return OpenAIEmbeddingModel(**kwargs)
        elif model_type == "cohere":
            return CohereEmbeddingModel(**kwargs)
        else:
            raise ValueError(f"지원하지 않는 모델 타입: {model_type}")
    
    def encode(self, texts: Union[str, List[str]]) -> np.ndarray:
        """텍스트를 벡터로 인코딩"""
        if isinstance(texts, str):
            return self.model.encode_single(texts)
        else:
            return self.model.encode(texts)
    
    def get_dimension(self) -> int:
        """임베딩 차원 반환"""
        return self.model.get_dimension()
    
    def similarity(self, text1: str, text2: str) -> float:
        """두 텍스트 간의 코사인 유사도 계산"""
        vec1 = self.encode(text1)
        vec2 = self.encode(text2)
        
        # 정규화
        vec1_norm = vec1 / np.linalg.norm(vec1)
        vec2_norm = vec2 / np.linalg.norm(vec2)
        
        # 코사인 유사도
        similarity = np.dot(vec1_norm, vec2_norm)
        return float(similarity)
    
    def batch_similarity(self, query: str, texts: List[str]) -> List[float]:
        """쿼리와 텍스트 리스트 간의 유사도 계산"""
        query_vec = self.encode(query)
        text_vecs = self.encode(texts)
        
        similarities = []
        for text_vec in text_vecs:
            # 정규화
            query_norm = query_vec / np.linalg.norm(query_vec)
            text_norm = text_vec / np.linalg.norm(text_vec)
            
            # 코사인 유사도
            similarity = np.dot(query_norm, text_norm)
            similarities.append(float(similarity))
        
        return similarities

# 사용 예시
if __name__ == "__main__":
    # 로컬 모델 테스트
    try:
        embedding_model = EmbeddingModel("local")
        texts = ["라면 수출 규정", "중국 식품 안전 기준", "FDA 라벨 요구사항"]
        embeddings = embedding_model.encode(texts)
        print(f"임베딩 생성 완료: {embeddings.shape}")
        
        similarity = embedding_model.similarity("라면 수출", "중국 라면 규정")
        print(f"유사도: {similarity:.4f}")
        
    except Exception as e:
        print(f"테스트 실패: {e}")
