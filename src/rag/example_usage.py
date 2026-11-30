#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
📚 KATI RAG 시스템 사용 예시
- 실제 사용 시나리오별 예제 코드
- 다양한 설정 및 옵션 활용법
- 문제 해결 및 디버깅 방법
"""

import os
import logging
import numpy as np
from datetime import datetime

# RAG 모듈 import
from .rag_engine import RAGEngine
from .embedding_model import EmbeddingModel
from .vector_store import VectorStore
from .document_processor import DocumentProcessor

# 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

def create_sample_documents():
    """샘플 문서 생성 (테스트용)"""
    documents = {}
    
    # 중국 수출 규정 문서
    documents["중국_라면_수출규정.md"] = """# 중국 라면 수출 규정 가이드

## 기본 요구사항

### 1. 라벨 표시
- 중국어 표기 필수 (제품명, 성분, 원산지, 유통기한)
- 원산지 명시 필수 (중국어로 표기)
- 알레르기 정보 표시 (8대 알레르기 원료)

### 2. 식품 안전 기준
- 방부제 함량 제한: 0.1% 이하 (BHA, BHT, TBHQ 등)
- 식품안전인증 필요 (GB 2760-2014 기준)
- 미생물 기준: 총균수 10,000 CFU/g 이하

### 3. 영양성분표
- 100g당 열량, 단백질, 지방, 탄수화물, 나트륨 표시
- 식품첨가물 기준 준수
- 원산지 명시 필수

## 수출 절차

### 1단계: 사전 준비
- 중국어 라벨 준비
- 식품안전인증서 발급
- 원산지 증명서 준비

### 2단계: 검사 및 승인
- 중국 검역소 검사
- 라벨 승인
- 통관 절차

### 3단계: 배송 및 모니터링
- 안전한 배송
- 현지 모니터링
- 피드백 수집
"""
    
    # 미국 FDA 가이드 문서
    documents["미국_FDA_라면가이드.md"] = """# 미국 FDA 라면 수출 가이드

## FDA 요구사항

### 1. 라벨 규정
- 영어 사용 필수
- 9대 알레르기 성분 강조 표시
- 영양성분표 (Nutrition Facts)
- 서빙 사이즈 및 일일 영양 기준치

### 2. 식품 안전
- HACCP 기준 준수
- 미생물 기준: 대장균군 음성
- 방부제 사용 제한
- 식품첨가물 승인 목록 준수

### 3. 통관 요구사항
- FDA 사전 승인
- 라벨 검토
- 검역 검사
- 통관 신고

## 알레르기 표시

### 9대 알레르기 원료
1. 우유 (Milk)
2. 계란 (Eggs)
3. 생선 (Fish)
4. 조개류 (Shellfish)
5. 견과류 (Tree nuts)
6. 땅콩 (Peanuts)
7. 밀 (Wheat)
8. 대두 (Soybeans)
9. 참깨 (Sesame)

## 영양성분표 형식

### 필수 정보
- 서빙 사이즈
- 서빙당 수량
- 열량 (Calories)
- 총 지방 (Total Fat)
- 나트륨 (Sodium)
- 총 탄수화물 (Total Carbohydrate)
- 단백질 (Protein)
"""
    
    # 한국 식약처 규정 문서
    documents["한국_식약처_라면규정.md"] = """# 한국 식약처 라면 규정

## 국내 판매 규정

### 1. 라벨 표시
- 한국어 사용 필수
- 12대 알레르기 성분 표시
- 영양성분표 표시
- 원산지 표시

### 2. 식품 안전
- 식약처 승인 식품첨가물만 사용
- 미생물 기준 준수
- 방부제 사용 제한
- 유통기한 표시

### 3. 품질 관리
- HACCP 기준 준수
- 정기 품질 검사
- 불량품 회수 시스템
- 소비자 피드백 관리

## 알레르기 표시

### 12대 알레르기 원료
1. 우유
2. 계란
3. 생선
4. 조개류
5. 견과류
6. 땅콩
7. 밀
8. 대두
9. 참깨
10. 복숭아
11. 토마토
12. 아황산류

## 영양성분표

### 표시 항목
- 1회 제공량당 영양성분
- 100g당 영양성분
- 일일 영양 기준치 대비 비율
- 열량, 단백질, 지방, 탄수화물, 나트륨
"""
    
    # 문서 파일 생성
    os.makedirs("sample_documents", exist_ok=True)
    
    for filename, content in documents.items():
        filepath = os.path.join("sample_documents", filename)
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"샘플 문서 생성: {filepath}")
    
    return ["sample_documents/" + filename for filename in documents.keys()]

def basic_rag_example():
    """기본 RAG 시스템 사용 예시"""
    print("\n" + "="*50)
    print("🚀 기본 RAG 시스템 사용 예시")
    print("="*50)
    
    try:
        # 1. 컴포넌트 초기화
        print("1️⃣ 컴포넌트 초기화 중...")
        embedding_model = EmbeddingModel("local")
        vector_store = VectorStore("local", store_path="example_vector_store", dimension=384)
        document_processor = DocumentProcessor(chunk_size=800, chunk_overlap=150)
        
        # 2. RAG 엔진 생성
        print("2️⃣ RAG 엔진 생성 중...")
        rag_engine = RAGEngine(
            embedding_model=embedding_model,
            vector_store=vector_store,
            document_processor=document_processor,
            config={
                "default_top_k": 8,
                "default_threshold": 0.3,
                "max_context_length": 3000,
                "enable_reranking": True
            }
        )
        
        # 3. 샘플 문서 생성
        print("3️⃣ 샘플 문서 생성 중...")
        document_files = create_sample_documents()
        
        # 4. 문서 처리 및 벡터 저장소 구축
        print("4️⃣ 문서 처리 및 벡터 저장소 구축 중...")
        add_result = rag_engine.add_documents(document_files)
        print(f"✅ 문서 처리 완료: {add_result['processed_files']}개 파일, {add_result['total_chunks']}개 청크")
        
        # 5. 기본 쿼리 테스트
        print("\n5️⃣ 기본 쿼리 테스트...")
        questions = [
            "중국으로 라면을 수출할 때 필요한 규정은 무엇인가요?",
            "미국 FDA의 알레르기 표시 요구사항은?",
            "한국에서 라면을 판매할 때 알레르기 성분은 몇 개인가요?"
        ]
        
        for i, question in enumerate(questions, 1):
            print(f"\n--- 질문 {i} ---")
            print(f"질문: {question}")
            
            response = rag_engine.query(question)
            
            print(f"답변: {response.answer}")
            print(f"신뢰도: {response.confidence_score:.3f}")
            print(f"처리시간: {response.processing_time:.2f}초")
            print(f"출처 문서 수: {len(response.sources)}")
        
        # 6. 시스템 통계 확인
        print("\n6️⃣ 시스템 통계 확인...")
        stats = rag_engine.get_system_stats()
        print(f"벡터 저장소: {stats['vector_store']}")
        print(f"임베딩 모델: {stats['embedding_model']}")
        
        return rag_engine
        
    except Exception as e:
        print(f"❌ 기본 RAG 예시 실행 실패: {e}")
        return None

def advanced_rag_example(rag_engine):
    """고급 RAG 기능 사용 예시"""
    print("\n" + "="*50)
    print("🔬 고급 RAG 기능 사용 예시")
    print("="*50)
    
    try:
        # 1. 필터링된 쿼리
        print("1️⃣ 필터링된 쿼리...")
        filters = {"country": "중국", "category": "규정"}
        question = "중국 수출 규정에서 라벨 요구사항은?"
        
        response = rag_engine.query(question, filters=filters, top_k=5, threshold=0.4)
        print(f"질문: {question}")
        print(f"필터: {filters}")
        print(f"답변: {response.answer}")
        print(f"신뢰도: {response.confidence_score:.3f}")
        
        # 2. 상세 설정 쿼리
        print("\n2️⃣ 상세 설정 쿼리...")
        question = "미국 FDA 알레르기 표시 규정"
        
        response = rag_engine.query(
            question=question,
            top_k=10,
            threshold=0.5,
            filters={"country": "미국"}
        )
        print(f"질문: {question}")
        print(f"답변: {response.answer}")
        print(f"검색 결과 수: {len(response.search_results)}")
        
        # 3. 유사도 분석
        print("\n3️⃣ 유사도 분석...")
        query1 = "라면 수출 규정"
        query2 = "중국 라면 라벨 요구사항"
        
        similarity = rag_engine.embedding_model.similarity(query1, query2)
        print(f"쿼리 1: {query1}")
        print(f"쿼리 2: {query2}")
        print(f"유사도: {similarity:.4f}")
        
        # 4. 배치 검색
        print("\n4️⃣ 배치 검색...")
        queries = [
            "방부제 함량 제한",
            "알레르기 정보 표시",
            "영양성분표 요구사항"
        ]
        
        query_embeddings = [rag_engine.embedding_model.encode(q) for q in queries]
        batch_results = rag_engine.vector_store.batch_search(query_embeddings, top_k=3)
        
        for i, (query, results) in enumerate(zip(queries, batch_results)):
            print(f"\n쿼리 {i+1}: {query}")
            print(f"검색 결과: {len(results)}개")
            if results:
                print(f"최고 점수: {results[0].score:.3f}")
        
    except Exception as e:
        print(f"❌ 고급 RAG 예시 실행 실패: {e}")

def performance_optimization_example(rag_engine):
    """성능 최적화 예시"""
    print("\n" + "="*50)
    print("⚡ 성능 최적화 예시")
    print("="*50)
    
    try:
        # 1. 다양한 임계값 테스트
        print("1️⃣ 다양한 임계값 테스트...")
        question = "라면 수출 규정"
        thresholds = [0.0, 0.2, 0.4, 0.6, 0.8]
        
        for threshold in thresholds:
            start_time = datetime.now()
            response = rag_engine.query(question, threshold=threshold, top_k=10)
            processing_time = (datetime.now() - start_time).total_seconds()
            
            print(f"임계값 {threshold}: {len(response.search_results)}개 결과, "
                  f"신뢰도 {response.confidence_score:.3f}, "
                  f"처리시간 {processing_time:.3f}초")
        
        # 2. 다양한 top_k 값 테스트
        print("\n2️⃣ 다양한 top_k 값 테스트...")
        question = "식품 안전 기준"
        top_k_values = [3, 5, 8, 10, 15]
        
        for top_k in top_k_values:
            start_time = datetime.now()
            response = rag_engine.query(question, top_k=top_k)
            processing_time = (datetime.now() - start_time).total_seconds()
            
            print(f"top_k {top_k}: {len(response.search_results)}개 결과, "
                  f"처리시간 {processing_time:.3f}초")
        
        # 3. 메모리 사용량 최적화
        print("\n3️⃣ 메모리 사용량 최적화...")
        # 청크 크기 조정
        small_processor = DocumentProcessor(chunk_size=400, chunk_overlap=80)
        large_processor = DocumentProcessor(chunk_size=1200, chunk_overlap=200)
        
        print(f"작은 청크: {small_processor.chunk_size} 문자, 겹침: {small_processor.chunk_overlap}")
        print(f"큰 청크: {large_processor.chunk_size} 문자, 겹침: {large_processor.chunk_overlap}")
        
    except Exception as e:
        print(f"❌ 성능 최적화 예시 실행 실패: {e}")

def troubleshooting_example():
    """문제 해결 예시"""
    print("\n" + "="*50)
    print("🔧 문제 해결 예시")
    print("="*50)
    
    try:
        # 1. 의존성 확인
        print("1️⃣ 의존성 확인...")
        
        # FAISS 확인
        try:
            import faiss
            print("✅ FAISS 사용 가능")
        except ImportError:
            print("❌ FAISS 설치 필요: pip install faiss-cpu")
        
        # SentenceTransformers 확인
        try:
            import sentence_transformers
            print("✅ SentenceTransformers 사용 가능")
        except ImportError:
            print("❌ SentenceTransformers 설치 필요: pip install sentence-transformers")
        
        # NLTK 확인
        try:
            import nltk
            print("✅ NLTK 사용 가능")
        except ImportError:
            print("❌ NLTK 설치 필요: pip install nltk")
        
        # 2. 모델 다운로드 확인
        print("\n2️⃣ 모델 다운로드 확인...")
        try:
            from sentence_transformers import SentenceTransformer
            model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
            print("✅ 기본 모델 다운로드 완료")
        except Exception as e:
            print(f"❌ 모델 다운로드 실패: {e}")
            print("💡 해결방법: 인터넷 연결 확인 또는 프록시 설정")
        
        # 3. 메모리 사용량 확인
        print("\n3️⃣ 메모리 사용량 확인...")
        try:
            import psutil
            memory = psutil.virtual_memory()
            print(f"✅ 총 메모리: {memory.total / (1024**3):.1f} GB")
            print(f"✅ 사용 가능 메모리: {memory.available / (1024**3):.1f} GB")
            
            if memory.available < 2 * (1024**3):  # 2GB 미만
                print("⚠️ 메모리 부족 가능성 - 청크 크기 줄이기 권장")
            else:
                print("✅ 메모리 충분")
        except ImportError:
            print("ℹ️ psutil 설치 필요: pip install psutil")
        
    except Exception as e:
        print(f"❌ 문제 해결 예시 실행 실패: {e}")

def main():
    """메인 실행 함수"""
    print("🚀 KATI RAG 시스템 사용 예시 시작")
    print("="*60)
    
    try:
        # 1. 기본 RAG 예시
        rag_engine = basic_rag_example()
        
        if rag_engine:
            # 2. 고급 기능 예시
            advanced_rag_example(rag_engine)
            
            # 3. 성능 최적화 예시
            performance_optimization_example(rag_engine)
        
        # 4. 문제 해결 예시
        troubleshooting_example()
        
        print("\n" + "="*60)
        print("✅ 모든 예시 실행 완료!")
        print("="*60)
        
        # 샘플 문서 정리
        import shutil
        if os.path.exists("sample_documents"):
            shutil.rmtree("sample_documents")
            print("🧹 샘플 문서 정리 완료")
        
    except Exception as e:
        print(f"❌ 메인 실행 실패: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
