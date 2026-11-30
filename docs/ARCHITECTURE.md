# EasyTrax 구조와 설계 결정

이 문서는 저장소의 모듈이 **어떻게 연결되는지**, 그리고 왜 그렇게 나눴는지를 정리합니다.

## 1. 전체 흐름

```mermaid
sequenceDiagram
    participant U as 사용자
    participant W as Flask (app.py / blueprints)
    participant O as Gemini OCR
    participant G as 워크플로우 상태 머신
    participant R as RAG 엔진
    participant C as 준수성 검사
    participant P as PDF 생성

    U->>W: 라벨/서류 이미지 업로드
    W->>O: 이미지 → 필드 추출 요청
    O-->>W: 구조화된 JSON (신뢰도 포함)
    W->>G: 추출 결과 전달
    alt 신뢰도 낮음
        G-->>U: 사용자 검토·보완 단계로 회송
    else 신뢰도 충분
        G-->>U: 확정 단계
    end
    U->>W: HS 코드 / 규제 질의
    W->>R: 하이브리드 검색
    R-->>W: 근거 문서 + 답변
    U->>W: 준수성 검사 요청
    W->>C: 국가별 필수 표기·언어·형식 검증
    C-->>U: 위반 항목 리포트
    U->>W: 서류 생성 요청
    W->>P: 템플릿 좌표 매핑 후 렌더링
    P-->>U: PDF 다운로드
```

## 2. 계층별 모듈

| 계층 | 모듈 | 역할 |
|---|---|---|
| 수집 | `customs_real_api.py` | 관세청 UNI-PASS: HS 코드·관세율 조회 |
| 수집 | `kotra_data_collector.py` | KOTRA 시장정보·통관거부 사례 수집 |
| 수집 | `mfds_real_api.py` | 식약처 식품영양성분 DB 조회 |
| 검색 | `src/rag/document_processor.py` | 마크다운·PDF·텍스트 로딩, 의미 단위 청킹, 메타데이터 정규화 |
| 검색 | `src/rag/embedding_model.py` | SentenceTransformers(로컬) / OpenAI / Cohere 임베딩, 모델 캐싱 |
| 검색 | `src/rag/vector_store.py` | FAISS 로컬 벡터 저장소, 유사도 검색, 메타데이터 필터 |
| 검색 | `src/rag/blended_rag_engine.py` | Dense + Sparse 점수 융합, 적응형 임계값, 재랭킹 |
| 검색 | `src/rag/enhanced_rag_engine.py` | 컨텍스트 확장·질의 재작성 등 상위 기능 |
| 검색 | `src/rag/advanced_features.py` | 캐싱, 배치 질의 등 운영 기능 |
| AI | `ai_modules/ai_router.py` | Gemini → 로컬 RAG → 무료 API 폴백 체인 |
| AI | `ai_modules/postgresql_ai_router.py` | 규제 지식이 적재된 PostgreSQL 기반 검색 |
| AI | `ai_modules/local_rag_router.py` | 외부 API 없이 로컬 코퍼스로 답변 |
| AI | `free_ai_api_integration.py` | HuggingFace / OpenRouter / Ollama 폴백 |
| 분류 | `hs_code_classifier.py` | 제품 정보 → HS 코드 후보·신뢰도 |
| 분류 | `hs_rule_engine.py` | 관세청 HS 분류 규칙 |
| OCR | `gemini_ocr_engine.py` | 라벨 이미지 필드 구조화 추출 |
| 생성 | `document_generator.py` | 국가·품목별 필요 서류 데이터 구성 |
| 생성 | `smart_template_mapper.py` | 양식 PDF 필드 ↔ 데이터 좌표 매핑 |
| 생성 | `enhanced_template_pdf_generator.py` | 양식 기반 PDF 렌더링 |
| 생성 | `advanced_label_generator.py` | 다국어 라벨 생성 |
| 생성 | `nutrition_label_generator.py` | 국가별 영양성분표 생성 |
| 검증 | `label_compliance_checker.py` | 국가별 필수 표기·언어·형식 검사 |
| 검증 | `customs_tfidf_matcher.py`, `customs_excel_matcher.py` | 통관 거부 사례 유사도 매칭 |
| 운영 | `integrated_workflow.py` | 업로드 → OCR → 검토 → 확정 상태 머신 |
| 운영 | `project_progress_calculator.py` | 체크리스트 가중치 기반 진행률 자동 계산 |
| 운영 | `real_time_regulation_monitor.py` | 규제 변경 주기 확인 |
| 웹 | `app.py`, `blueprints/` | 화면 12개와 API 라우트 |

## 3. 업로드 처리 상태 머신

`integrated_workflow.py`의 단계(`WorkflowStep`)는 다음과 같고, 모든 단계는 저장 가능한 상태 객체
(`WorkflowState`)로 남습니다.

```
FILE_UPLOAD → OCR_PROCESSING → AI_EXTRACTION_SUCCESS ─┐
                     │                                ├→ USER_REVIEW → FINAL_CONFIRMATION
                     └→ AI_EXTRACTION_FAILED → USER_SUPPLEMENT ─┘
```

- OCR이 신뢰도 기준을 넘으면 `USER_REVIEW`로, 못 넘으면 `USER_SUPPLEMENT`로 보냅니다.
- 어느 쪽이든 **사람이 확인한 뒤에만** `FINAL_CONFIRMATION`에 도달합니다.
  수출 서류는 한 필드 오기입이 통관 거부로 이어지므로 자동 확정을 열어 두지 않았습니다.

## 4. 진행률 계산

기본 체크리스트는 4개 대분류(각 25%)로 나뉘고, 각 대분류 안에 다시 가중치가 있는 하위 작업이 있습니다.

| 대분류 | 하위 작업 (가중치) |
|---|---|
| 수출 규정 분석 | 대상국 규제 조사 40 / 제품 분류 확인 30 / 규제 요구사항 분석 30 |
| 라벨 규정 준수 검사 | 라벨 업로드 20 / OCR 30 / 준수 검사 35 / 문제 해결 15 |
| 수출 문서 생성 | 템플릿 선택 20 / 데이터 입력 40 / 문서 생성 25 / 검토·승인 15 |
| 최종 검토 및 완료 | 최종 검토 50 / 품질 확인 30 / 완료 20 |

체크리스트 달성률과 예정일 대비 시간 경과를 함께 반영해 진행률을 계산하고, 계산 이력을 별도로 남깁니다.

## 5. 데이터 모델

`database_schema.sql`은 통관 거부 사례(`customs_rejection_cases`), 규제(`regulations`),
인증(`certifications`), FAQ(`faqs`), 키워드 매핑(`keyword_mappings`), 사용자 질의(`user_queries`)를
정의합니다. 프로젝트·체크리스트는 `models.py`의 SQLAlchemy ORM으로 관리합니다.

## 6. 설계 결정과 트레이드오프

| 결정 | 이유 | 감수한 것 |
|---|---|---|
| AI 폴백 체인 | 외부 API 장애·할당량 소진에도 화면이 멈추지 않게 | 답변 품질이 경로마다 달라짐 → 신뢰도 필드로 노출 |
| 하이브리드 검색 | 조문 번호(키워드)와 의미 유사도를 동시에 만족 | 인덱스 2개 유지 비용, 융합 가중치 튜닝 필요 |
| OCR 후 사람 검토 필수 | 서류 오류의 비용이 크다 | 완전 자동화가 아님 |
| 양식 좌표를 데이터로 분리 | 양식 개정 시 코드 수정 없이 대응 | 매핑 파일 관리 필요 |
| 비밀값 기본값 없음 | 저장소에 자격증명이 남지 않게 | 환경변수 미설정 시 해당 기능 비활성화 |
| 모놀리식 → blueprints 분리 | 도메인별 변경 범위 축소 | 일부 화면 라우트는 분리 미완 |

> `src/rag/blended_rag_engine.py` 상단에 인용한 "F1 68%" 등의 수치는 참고한 논문(IEEE 2024,
> *Blended RAG*)의 보고값이며, 이 저장소에서 별도로 측정한 값이 아닙니다.
