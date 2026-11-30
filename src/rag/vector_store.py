#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
🗄️ 벡터 데이터베이스 관리 시스템
- FAISS, Chroma, Pinecone 등 다양한 벡터 DB 지원
- 로컬 벡터 저장소 구현
- 벡터 검색 및 유사도 계산
- 메타데이터 관리
"""

import os
import json
import logging
import numpy as np
from typing import List, Dict, Any, Optional, Tuple, Union
from abc import ABC, abstractmethod
import pickle
import time
from dataclasses import dataclass, asdict
import hashlib

# FAISS 벡터 데이터베이스
try:
    import faiss
    FAISS_AVAILABLE = True
except ImportError:
    FAISS_AVAILABLE = False

# Chroma 벡터 데이터베이스 (선택적)
try:
    import chromadb
    from chromadb.config import Settings
    CHROMA_AVAILABLE = True
except ImportError:
    CHROMA_AVAILABLE = False
    print("ChromaDB not available, using FAISS only")

# Pinecone 벡터 데이터베이스
try:
    import pinecone
    PINECONE_AVAILABLE = True
except ImportError:
    PINECONE_AVAILABLE = False

@dataclass
class Document:
    """문서 데이터 구조"""
    id: str
    content: str
    metadata: Dict[str, Any]
    embedding: Optional[np.ndarray] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

@dataclass
class SearchResult:
    """검색 결과 데이터 구조"""
    document: Document
    score: float
    rank: int

class BaseVectorStore(ABC):
    """벡터 저장소 기본 클래스"""
    
    @abstractmethod
    def add_documents(self, documents: List[Document], embedding_model=None) -> List[str]:
        """문서 추가"""
        pass
    
    @abstractmethod
    def search(self, query: str, top_k: int = 10, threshold: float = 0.0) -> List[SearchResult]:
        """벡터 검색"""
        pass
    
    @abstractmethod
    def delete_document(self, doc_id: str) -> bool:
        """문서 삭제"""
        pass
    
    @abstractmethod
    def get_document(self, doc_id: str) -> Optional[Document]:
        """문서 조회"""
        pass
    
    @abstractmethod
    def get_stats(self) -> Dict[str, Any]:
        """저장소 통계"""
        pass

class LocalVectorStore(BaseVectorStore):
    """로컬 벡터 저장소 (FAISS 기반)"""
    
    def __init__(self, store_path: str = "vector_store", dimension: int = 384):
        self.store_path = store_path
        self.dimension = dimension
        self.documents: Dict[str, Document] = {}
        self.embeddings: List[np.ndarray] = []
        self.document_ids: List[str] = []
        
        # FAISS 인덱스 초기화
        if FAISS_AVAILABLE:
            self.index = faiss.IndexFlatIP(dimension)  # Inner Product (코사인 유사도)
        else:
            self.index = None
            logging.warning("FAISS가 설치되지 않아 로컬 벡터 저장소를 사용할 수 없습니다.")
        
        # 저장소 로드
        self._load_store()
        
        logging.info(f"로컬 벡터 저장소 초기화 완료: {store_path}")
    
    def add_documents(self, documents: List[Document], embedding_model=None) -> List[str]:
        """문서 추가"""
        if not self.index:
            raise RuntimeError("FAISS 인덱스가 초기화되지 않았습니다.")
        
        added_ids = []
        for doc in documents:
            # 임베딩이 없으면 생성
            if doc.embedding is None:
                if embedding_model is None:
                    logging.warning(f"문서 {doc.id}의 임베딩이 없고 임베딩 모델도 제공되지 않았습니다.")
                    continue
                try:
                    doc.embedding = embedding_model.encode(doc.content)
                except Exception as e:
                    logging.error(f"문서 {doc.id}의 임베딩 생성 실패: {e}")
                    continue
            
            # 문서 저장
            self.documents[doc.id] = doc
            self.embeddings.append(doc.embedding)
            self.document_ids.append(doc.id)
            added_ids.append(doc.id)
            
            # FAISS 인덱스에 벡터 추가
            embedding_reshaped = doc.embedding.reshape(1, -1).astype('float32')
            self.index.add(embedding_reshaped)
        
        # 저장소 저장
        self._save_store()
        
        logging.info(f"{len(added_ids)}개 문서 추가 완료")
        return added_ids
    
    def search(self, query_embedding: np.ndarray, top_k: int = 10, threshold: float = 0.0) -> List[SearchResult]:
        """벡터 검색"""
        if not self.index or len(self.embeddings) == 0:
            return []
        
        # 쿼리 벡터 정규화
        query_reshaped = query_embedding.reshape(1, -1).astype('float32')
        
        # FAISS 검색
        scores, indices = self.index.search(query_reshaped, min(top_k, len(self.embeddings)))
        
        results = []
        for i, (score, idx) in enumerate(zip(scores[0], indices[0])):
            if idx < 0 or score < threshold:
                continue
            
            doc_id = self.document_ids[idx]
            document = self.documents[doc_id]
            
            result = SearchResult(
                document=document,
                score=float(score),
                rank=i + 1
            )
            results.append(result)
        
        return results
    
    def delete_document(self, doc_id: str) -> bool:
        """문서 삭제"""
        if doc_id not in self.documents:
            return False
        
        # 문서 제거
        del self.documents[doc_id]
        
        # 인덱스 재구성 (FAISS는 삭제를 직접 지원하지 않음)
        self._rebuild_index()
        
        # 저장소 저장
        self._save_store()
        
        logging.info(f"문서 삭제 완료: {doc_id}")
        return True
    
    def get_document(self, doc_id: str) -> Optional[Document]:
        """문서 조회"""
        return self.documents.get(doc_id)
    
    def get_stats(self) -> Dict[str, Any]:
        """저장소 통계"""
        return {
            "total_documents": len(self.documents),
            "total_embeddings": len(self.embeddings),
            "dimension": self.dimension,
            "store_path": self.store_path,
            "index_type": "FAISS" if FAISS_AVAILABLE else "None"
        }
    
    def _rebuild_index(self):
        """FAISS 인덱스 재구성"""
        if not FAISS_AVAILABLE:
            return
        
        # 기존 인덱스 제거
        self.index = faiss.IndexFlatIP(self.dimension)
        
        # 임베딩 재구성
        self.embeddings = []
        self.document_ids = []
        
        for doc_id, doc in self.documents.items():
            if doc.embedding is not None:
                self.embeddings.append(doc.embedding)
                self.document_ids.append(doc_id)
        
        # 새 인덱스에 벡터 추가
        if self.embeddings:
            embeddings_array = np.array(self.embeddings).astype('float32')
            self.index.add(embeddings_array)
    
    def _save_store(self):
        """저장소 저장"""
        os.makedirs(self.store_path, exist_ok=True)
        
        # 문서 저장
        docs_file = os.path.join(self.store_path, "documents.pkl")
        with open(docs_file, 'wb') as f:
            pickle.dump(self.documents, f)
        
        # 임베딩 저장
        embeddings_file = os.path.join(self.store_path, "embeddings.pkl")
        with open(embeddings_file, 'wb') as f:
            pickle.dump(self.embeddings, f)
        
        # 문서 ID 저장
        ids_file = os.path.join(self.store_path, "document_ids.pkl")
        with open(ids_file, 'wb') as f:
            pickle.dump(self.document_ids, f)
        
        # FAISS 인덱스 저장
        if self.index:
            index_file = os.path.join(self.store_path, "faiss_index.bin")
            faiss.write_index(self.index, index_file)
    
    def _load_store(self):
        """저장소 로드"""
        docs_file = os.path.join(self.store_path, "documents.pkl")
        embeddings_file = os.path.join(self.store_path, "embeddings.pkl")
        ids_file = os.path.join(self.store_path, "document_ids.pkl")
        index_file = os.path.join(self.store_path, "faiss_index.bin")
        
        if (os.path.exists(docs_file) and os.path.exists(embeddings_file) and 
            os.path.exists(ids_file) and os.path.exists(index_file)):
            
            # 문서 로드
            with open(docs_file, 'rb') as f:
                self.documents = pickle.load(f)
            
            # 임베딩 로드
            with open(embeddings_file, 'rb') as f:
                self.embeddings = pickle.load(f)
            
            # 문서 ID 로드
            with open(ids_file, 'rb') as f:
                self.document_ids = pickle.load(f)
            
            # FAISS 인덱스 로드
            if FAISS_AVAILABLE:
                self.index = faiss.read_index(index_file)
            
            logging.info(f"저장소 로드 완료: {len(self.documents)}개 문서")

class ChromaVectorStore(BaseVectorStore):
    """Chroma 벡터 데이터베이스"""
    
    def __init__(self, store_path: str = "chroma_store", collection_name: str = "kati_documents"):
        if not CHROMA_AVAILABLE:
            raise ImportError("chromadb가 설치되지 않았습니다.")
        
        self.store_path = store_path
        self.collection_name = collection_name
        
        # Chroma 클라이언트 초기화
        self.client = chromadb.PersistentClient(path=store_path)
        
        # 컬렉션 생성 또는 로드
        try:
            self.collection = self.client.get_collection(collection_name)
        except:
            self.collection = self.client.create_collection(
                name=collection_name,
                metadata={"description": "KATI 수출 지원 시스템 문서 컬렉션"}
            )
        
        logging.info(f"Chroma 벡터 저장소 초기화 완료: {store_path}")
    
    def add_documents(self, documents: List[Document]) -> List[str]:
        """문서 추가"""
        ids = []
        contents = []
        metadatas = []
        embeddings = []
        
        for doc in documents:
            if doc.embedding is None:
                continue
            
            ids.append(doc.id)
            contents.append(doc.content)
            metadatas.append(doc.metadata)
            embeddings.append(doc.embedding.tolist())
        
        if ids:
            self.collection.add(
                ids=ids,
                documents=contents,
                metadatas=metadatas,
                embeddings=embeddings
            )
        
        logging.info(f"{len(ids)}개 문서 추가 완료")
        return ids
    
    def search(self, query_embedding: np.ndarray, top_k: int = 10, threshold: float = 0.0) -> List[SearchResult]:
        """벡터 검색"""
        results = self.collection.query(
            query_embeddings=[query_embedding.tolist()],
            n_results=top_k
        )
        
        search_results = []
        if results['ids'] and results['ids'][0]:
            for i, (doc_id, content, metadata, distance) in enumerate(zip(
                results['ids'][0], results['documents'][0], 
                results['metadatas'][0], results['distances'][0]
            )):
                # 거리를 유사도 점수로 변환 (Chroma는 거리 반환)
                score = 1.0 / (1.0 + distance)
                
                if score >= threshold:
                    document = Document(
                        id=doc_id,
                        content=content,
                        metadata=metadata or {},
                        embedding=None  # Chroma에서 별도 저장
                    )
                    
                    result = SearchResult(
                        document=document,
                        score=score,
                        rank=i + 1
                    )
                    search_results.append(result)
        
        return search_results
    
    def delete_document(self, doc_id: str) -> bool:
        """문서 삭제"""
        try:
            self.collection.delete(ids=[doc_id])
            logging.info(f"문서 삭제 완료: {doc_id}")
            return True
        except Exception as e:
            logging.error(f"문서 삭제 실패: {e}")
            return False
    
    def get_document(self, doc_id: str) -> Optional[Document]:
        """문서 조회"""
        try:
            result = self.collection.get(ids=[doc_id])
            if result['ids']:
                return Document(
                    id=result['ids'][0],
                    content=result['documents'][0],
                    metadata=result['metadatas'][0] or {},
                    embedding=None
                )
        except Exception as e:
            logging.error(f"문서 조회 실패: {e}")
        
        return None
    
    def get_stats(self) -> Dict[str, Any]:
        """저장소 통계"""
        try:
            count = self.collection.count()
            return {
                "total_documents": count,
                "store_path": self.store_path,
                "collection_name": self.collection_name,
                "index_type": "Chroma"
            }
        except Exception as e:
            logging.error(f"통계 조회 실패: {e}")
            return {"error": str(e)}

class VectorStore:
    """벡터 저장소 통합 관리 클래스"""
    
    def __init__(self, store_type: str = "local", **kwargs):
        """
        벡터 저장소 초기화
        
        Args:
            store_type: "local", "chroma", "pinecone" 중 선택
            **kwargs: 각 저장소별 설정 파라미터
        """
        self.store_type = store_type
        self.store = self._create_store(store_type, **kwargs)
        
        logging.info(f"벡터 저장소 초기화 완료: {store_type}")
    
    def _create_store(self, store_type: str, **kwargs) -> BaseVectorStore:
        """저장소 타입에 따른 벡터 저장소 생성"""
        if store_type == "local":
            return LocalVectorStore(**kwargs)
        elif store_type == "chroma":
            return ChromaVectorStore(**kwargs)
        elif store_type == "pinecone":
            # Pinecone 구현은 추후 추가
            raise NotImplementedError("Pinecone은 아직 구현되지 않았습니다.")
        else:
            raise ValueError(f"지원하지 않는 저장소 타입: {store_type}")
    
    def add_documents(self, documents: List[Document]) -> List[str]:
        """문서 추가"""
        return self.store.add_documents(documents)
    
    def search(self, query_embedding: np.ndarray, top_k: int = 10, threshold: float = 0.0) -> List[SearchResult]:
        """벡터 검색"""
        return self.store.search(query_embedding, top_k, threshold)
    
    def delete_document(self, doc_id: str) -> bool:
        """문서 삭제"""
        return self.store.delete_document(doc_id)
    
    def get_document(self, doc_id: str) -> Optional[Document]:
        """문서 조회"""
        return self.store.get_document(doc_id)
    
    def get_stats(self) -> Dict[str, Any]:
        """저장소 통계"""
        return self.store.get_stats()
    
    def batch_search(self, query_embeddings: List[np.ndarray], top_k: int = 10, threshold: float = 0.0) -> List[List[SearchResult]]:
        """배치 벡터 검색"""
        results = []
        for query_embedding in query_embeddings:
            result = self.search(query_embedding, top_k, threshold)
            results.append(result)
        return results

# 사용 예시
if __name__ == "__main__":
    # 로컬 벡터 저장소 테스트
    try:
        vector_store = VectorStore("local", store_path="test_vector_store", dimension=384)
        
        # 테스트 문서 생성
        test_docs = [
            Document(
                id="doc1",
                content="라면 수출 규정에 대한 가이드",
                metadata={"category": "규정", "country": "중국"},
                embedding=np.random.rand(384)
            ),
            Document(
                id="doc2", 
                content="FDA 라벨 요구사항 상세 설명",
                metadata={"category": "라벨", "country": "미국"},
                embedding=np.random.rand(384)
            )
        ]
        
        # 문서 추가
        doc_ids = vector_store.add_documents(test_docs)
        print(f"문서 추가 완료: {doc_ids}")
        
        # 통계 확인
        stats = vector_store.get_stats()
        print(f"저장소 통계: {stats}")
        
        # 검색 테스트
        query_embedding = np.random.rand(384)
        results = vector_store.search(query_embedding, top_k=5)
        print(f"검색 결과: {len(results)}개")
        
    except Exception as e:
        print(f"테스트 실패: {e}")
