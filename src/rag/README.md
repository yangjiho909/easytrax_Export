# 🚀 EasyTrax RAG (Retrieval-Augmented Generation) 시스템

## 📋 개요

EasyTrax RAG 시스템은 벡터 데이터베이스와 임베딩 모델을 활용한 진정한 RAG 구현입니다. 기존의 TF-IDF 기반 검색을 넘어서 의미 기반 검색과 컨텍스트 인식 답변 생성을 제공합니다.

## 🏗️ 시스템 아키텍처

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Document      │    │   Embedding     │    │   Vector        │
│   Processor     │───▶│   Model         │───▶│   Store         │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         │                       │                       │
         ▼                       ▼                       ▼
┌─────────────────────────────────────────────────────────────────┐
│                    RAG Engine                                  │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐            │
│  │   Query     │  │  Context    │  │   Answer    │            │
│  │  Processing │  │  Generation │  │  Generation │            │
│  └─────────────┘  └─────────────┘  └─────────────┘            │
└─────────────────────────────────────────────────────────────────┘
```

## 🔧 주요 컴포넌트

### 1. Document Processor (`document_processor.py`)
- **마크다운, PDF, 텍스트** 등 다양한 형식 지원
- **의미 단위 청킹** (의미적 경계를 고려한 분할)
- **메타데이터 추출** 및 정규화
- **전처리 및 정제**

### 2. Embedding Model (`embedding_model.py`)
- **다양한 임베딩 모델** 지원 (로컬/클라우드)
- **SentenceTransformers** (로컬)
- **OpenAI Embeddings** (클라우드)
- **Cohere Embeddings** (클라우드)
- **모델 캐싱** 및 성능 최적화

### 3. Vector Store (`vector_store.py`)
- **FAISS** 기반 로컬 벡터 저장소
- **Chroma** 벡터 데이터베이스
- **Pinecone** (추후 구현 예정)
- **벡터 검색** 및 유사도 계산
- **메타데이터 관리**

### 4. RAG Engine (`rag_engine.py`)
- **통합 RAG 워크플로우**
- **컨텍스트 인식** 답변 생성
- **신뢰도 점수** 계산
- **필터링 및 재순위화**

## 🚀 설치 및 설정

### 1. 필수 의존성 설치

```bash
# 기본 패키지
pip install numpy pandas

# 벡터 데이터베이스
pip install faiss-cpu  # CPU 버전
# pip install faiss-gpu  # GPU 버전 (선택사항)

# 임베딩 모델
pip install sentence-transformers

# 문서 처리
pip install markdown PyPDF2 nltk

# 벡터 저장소
pip install chromadb

# 선택적 패키지
pip install openai cohere  # 클라우드 임베딩용
```

### 2. 환경 변수 설정

```bash
# OpenAI API (선택사항)
export OPENAI_API_KEY="your-openai-api-key"

# Cohere API (선택사항)
export COHERE_API_KEY="your-cohere-api-key"
```

## 💻 사용법

### 1. 기본 RAG 시스템 초기화

```python
from src.rag import RAGEngine, EmbeddingModel, VectorStore, DocumentProcessor

# 컴포넌트 초기화
embedding_model = EmbeddingModel("local")  # 로컬 모델 사용
vector_store = VectorStore("local", store_path="kati_vector_store", dimension=384)
document_processor = DocumentProcessor(chunk_size=1000, chunk_overlap=200)

# RAG 엔진 생성
rag_engine = RAGEngine(
    embedding_model=embedding_model,
    vector_store=vector_store,
    document_processor=document_processor,
    config={
        "default_top_k": 10,
        "default_threshold": 0.3,
        "max_context_length": 4000,
        "enable_reranking": True
    }
)
```

### 2. 문서 추가 및 벡터 저장소 구축

```python
# 문서 파일 경로 리스트
document_files = [
    "documents/중국_수출규정.md",
    "documents/미국_FDA_가이드.md",
    "documents/한국_식약처_규정.md"
]

# 문서 처리 및 벡터 저장소 구축
result = rag_engine.add_documents(document_files)
print(f"처리된 문서: {result['processed_files']}")
print(f"생성된 청크: {result['total_chunks']}")
```

### 3. RAG 쿼리 실행

```python
# 기본 쿼리
question = "중국으로 라면을 수출할 때 필요한 규정은 무엇인가요?"
response = rag_engine.query(question)

print(f"질문: {question}")
print(f"답변: {response.answer}")
print(f"신뢰도: {response.confidence_score:.3f}")
print(f"처리시간: {response.processing_time:.2f}초")
print(f"출처 문서 수: {len(response.sources)}")

# 필터링된 쿼리
filters = {"country": "중국", "category": "규정"}
response = rag_engine.query(question, filters=filters)

# 상세 설정 쿼리
response = rag_engine.query(
    question=question,
    top_k=15,
    threshold=0.5,
    filters=filters
)
```

### 4. 시스템 상태 확인

```python
# 시스템 통계
stats = rag_engine.get_system_stats()
print(f"벡터 저장소 통계: {stats['vector_store']}")
print(f"임베딩 모델 정보: {stats['embedding_model']}")

# 벡터 저장소 통계
vector_stats = rag_engine.vector_store.get_stats()
print(f"총 문서 수: {vector_stats['total_documents']}")
print(f"임베딩 차원: {vector_stats['dimension']}")
```

## 📊 고급 기능

### 1. 다양한 임베딩 모델 사용

```python
# OpenAI 임베딩 사용
openai_embedding = EmbeddingModel("openai", model="text-embedding-ada-002")

# Cohere 임베딩 사용
cohere_embedding = EmbeddingModel("cohere", model="embed-english-v3.0")

# 로컬 모델 사용 (기본)
local_embedding = EmbeddingModel("local", model_name="sentence-transformers/all-MiniLM-L6-v2")
```

### 2. 다양한 벡터 저장소 사용

```python
# 로컬 FAISS 저장소
local_store = VectorStore("local", store_path="local_vectors", dimension=384)

# Chroma 벡터 데이터베이스
chroma_store = VectorStore("chroma", store_path="chroma_db", collection_name="kati_docs")
```

### 3. 문서 처리 커스터마이징

```python
# 청킹 설정 커스터마이징
processor = DocumentProcessor(
    chunk_size=800,      # 청크 크기
    chunk_overlap=150    # 청크 간 겹침
)

# 특정 문서 타입 지정
result = processor.process_document("document.pdf", document_type="pdf")
```

## 🔍 성능 최적화

### 1. 임베딩 모델 선택

- **로컬 모델**: 빠른 처리, 오프라인 사용 가능
- **클라우드 모델**: 높은 품질, API 비용 발생

### 2. 청킹 전략

- **의미 단위 청킹**: NLTK 기반 문장 단위 분할
- **기본 청킹**: 문자 수 기반 분할
- **겹침 설정**: 컨텍스트 연속성 보장

### 3. 검색 최적화

- **임계값 설정**: 관련성 낮은 결과 필터링
- **재순위화**: 검색 결과 품질 향상
- **필터링**: 메타데이터 기반 정확한 검색

## 📈 모니터링 및 로깅

### 1. 로깅 설정

```python
import logging

# 로깅 레벨 설정
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
```

### 2. 성능 메트릭

- **처리 시간**: 문서 처리 및 쿼리 응답 시간
- **정확도**: 검색 결과 관련성 점수
- **신뢰도**: 답변 품질 신뢰도 점수

## 🚨 문제 해결

### 1. 일반적인 오류

```python
# FAISS 설치 실패
# 해결: pip install faiss-cpu 또는 conda install faiss-cpu

# SentenceTransformers 모델 다운로드 실패
# 해결: 인터넷 연결 확인 및 프록시 설정

# 메모리 부족
# 해결: chunk_size 줄이기, 배치 처리 사용
```

### 2. 성능 문제

```python
# 느린 임베딩 생성
# 해결: 모델 캐싱 활성화, 배치 처리

# 검색 결과 품질 저하
# 해결: 임계값 조정, 재순위화 활성화

# 메모리 사용량 높음
# 해결: 청크 크기 조정, 불필요한 모델 제거
```

## 🔮 향후 계획

### 1. 단기 계획
- [ ] Pinecone 벡터 저장소 지원
- [ ] 더 정교한 답변 생성 모델
- [ ] 다국어 지원 강화

### 2. 중기 계획
- [ ] 실시간 문서 업데이트
- [ ] 사용자 피드백 기반 학습
- [ ] 고급 필터링 및 정렬

### 3. 장기 계획
- [ ] 멀티모달 RAG (이미지, 오디오)
- [ ] 분산 벡터 저장소
- [ ] 자동 품질 평가 시스템

## 📞 지원 및 문의

RAG 시스템 관련 문의사항이나 개선 제안이 있으시면 개발팀에 연락해주세요.

---

**EasyTrax RAG 시스템** - 지능형 수출 지원을 위한 차세대 지식 검색 엔진 🚀
