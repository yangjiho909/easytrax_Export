# 소스 코드 (src/)

도메인 로직 중 웹 계층과 분리된 모듈을 모아 둔 폴더입니다.

```
src/
├── rag/                          # 규제 지식 RAG 엔진
│   ├── document_processor.py     # 마크다운·PDF·텍스트 로딩, 의미 단위 청킹, 메타데이터 정규화
│   ├── embedding_model.py        # SentenceTransformers(로컬) / OpenAI / Cohere 임베딩
│   ├── vector_store.py           # FAISS 로컬 벡터 저장소, 유사도 검색, 메타데이터 필터
│   ├── rag_engine.py             # 질의 → 검색 → 컨텍스트 → 답변 파이프라인
│   ├── blended_rag_engine.py     # Dense + Sparse 하이브리드 검색, 재랭킹, 적응형 임계값
│   ├── enhanced_rag_engine.py    # 컨텍스트 확장, 질의 재작성 등 상위 기능
│   ├── advanced_features.py      # 캐싱, 배치 질의 등 운영 기능
│   ├── data_pipeline.py          # 원본 데이터 → 문서 → 인덱스 적재 파이프라인
│   └── example_usage.py          # 엔진 사용 예시
└── database/
    └── regulation_data_manager.py  # 규제 데이터 적재·조회 계층
```

## 사용 예시

```python
from src.rag.embedding_model import EmbeddingModel
from src.rag.vector_store import VectorStore
from src.rag.document_processor import DocumentProcessor
from src.rag.blended_rag_engine import BlendedRAGEngine

engine = BlendedRAGEngine(
    embedding_model=EmbeddingModel("local"),
    vector_store=VectorStore("local", store_path="kati_vector_store", dimension=384),
    document_processor=DocumentProcessor(),
)
result = engine.query("중국 수출 라면 라벨에 필요한 표시사항은?")
print(result.answer)
for doc in result.sources:
    print(doc.id, doc.metadata.get("title", ""))
```

RAG 스택(FAISS, SentenceTransformers)은 `requirements-rag.txt`로 따로 설치합니다.
설치하지 않아도 웹 애플리케이션은 나머지 기능으로 동작합니다.
