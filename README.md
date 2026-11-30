# EasyTrax

**AI-powered Export Compliance & Customs Document Automation (RAG + OCR + PDF)**

중소 식품 수출기업이 국가별 라벨 규제를 확인하고 상업송장·포장명세서 같은 수출 서류를 만드는 과정을
**공공데이터 수집 → 규제 검색(RAG) → 라벨 OCR → 서류 PDF 자동 생성 → 규제 준수 검사** 파이프라인으로
자동화한 Flask 웹 애플리케이션입니다.

| 항목 | 내용 |
|---|---|
| 언어 / 규모 | Python (Flask) · 이 저장소 기준 약 20,800줄, 53개 모듈 |
| 라우트 | 화면 12개 + REST API 70여 개 |
| 핵심 스택 | Flask, SQLAlchemy, FAISS + SentenceTransformers + BM25, Gemini 2.5 Flash-Lite, ReportLab / PyMuPDF, pandas |
| 배포 | Gunicorn + Docker |

---

## 1. 문제

식품을 처음 수출하는 중소기업은 다음을 **사람이 직접** 처리합니다.

- 국가별로 다른 라벨 필수 표기사항과 언어 요구사항을 규제 원문에서 찾아 확인
- 라벨 이미지에서 성분·원산지·유통기한 등을 눈으로 읽어 서류에 옮겨 적기
- HS 코드를 정하고 국가별 관세율·요건 확인
- 수출 서류(상업송장, 포장명세서, 영양성분표)를 엑셀·한글 양식에 다시 입력
- 통관 거부 사례를 검색해 같은 실수를 반복하지 않도록 점검

같은 정보가 관세청·KOTRA·식약처에 흩어져 있고, 서류마다 같은 값을 다시 입력해야 하므로
**오기입과 누락이 반복**됩니다. EasyTrax는 이 반복을 한 번의 업로드로 줄이는 것을 목표로 했습니다.

## 2. 해결 방식

```mermaid
flowchart LR
    A["공공데이터 수집<br/>관세청 UNI-PASS · KOTRA · 식약처"] --> B["규제 지식 저장소<br/>FAISS + 임베딩 + BM25 하이브리드 검색"]
    L["라벨 / 서류 이미지 업로드"] --> C["Gemini 2.5 Flash-Lite OCR<br/>필드 구조화 추출"]
    B --> D["HS 코드 분류<br/>규칙 엔진 + TF-IDF 학습 분류기"]
    C --> E["7단계 워크플로우<br/>추출 → 사용자 검토·보완 → 확정"]
    D --> E
    E --> F["서류 PDF 자동 생성<br/>상업송장 · 포장명세서 · 영양성분표"]
    B --> G["라벨 규제 준수 검사<br/>국가별 필수표기 · 언어 · 형식"]
    E --> G
    H["통관 거부 사례 매칭<br/>TF-IDF 유사도"] --> G
    G --> I["프로젝트 진행률 자동 계산<br/>+ 실시간 규제 모니터링"]
```

1. **수집** — `customs_real_api.py`(관세청 UNI-PASS), `kotra_data_collector.py`(KOTRA 시장·통관거부 사례),
   `mfds_real_api.py`(식약처 영양성분)가 공공 API/크롤러로 국가별 규제·사례·성분 데이터를 모읍니다.
2. **검색(RAG)** — `src/rag/`의 문서 처리 → 임베딩 → 벡터 저장 → 검색 파이프라인이
   밀집 벡터 검색과 BM25 키워드 검색을 결합해 근거 문서와 함께 답변을 만듭니다(`blended_rag_engine.py`).
3. **OCR** — `gemini_ocr_engine.py`가 라벨 이미지에서 품목명·성분·원산지·유통기한 등 필드를
   JSON으로 구조화합니다. 실패하면 사람이 보완하는 단계로 넘어갑니다.
4. **생성** — `smart_template_mapper.py`가 양식 PDF의 좌표와 필드를 매핑하고,
   `document_generator.py` / `enhanced_template_pdf_generator.py`가 실제 서류 PDF를 렌더링합니다.
5. **검증** — `label_compliance_checker.py`가 국가별 필수 표기사항·언어·형식을 검사하고,
   `customs_tfidf_matcher.py`가 과거 통관 거부 사례에서 유사 사례를 찾아 위험 요인을 보여줍니다.
6. **운영** — `project_progress_calculator.py`가 체크리스트 기반으로 진행률을 자동 계산하고,
   `real_time_regulation_monitor.py`가 규제 변경을 주기적으로 확인합니다.

## 3. 디렉터리 구조

```
app.py                          Flask 애플리케이션 (화면 + 핵심 API)
wsgi.py                         Gunicorn 진입점
blueprints/                     도메인별 라우팅 모듈 (HS 분류, 준수성, 서류 생성, 라벨, 통관거부, 프로젝트, 시스템)
ai_modules/                     AI 호출 라우터 (Gemini → 로컬 RAG → 무료 API 폴백)
src/rag/                        RAG 엔진 (문서 처리 · 임베딩 · 벡터 저장 · 하이브리드 검색)
src/database/                   규제 데이터 저장 계층
integrated_workflow.py          업로드 → OCR → 검토 → 확정 7단계 상태 머신
gemini_ocr_engine.py            라벨 이미지 OCR (Gemini 2.5 Flash-Lite)
hs_code_classifier.py           HS 코드 분류 (규칙 + 학습 모델)
hs_rule_engine.py               관세청 HS 분류 규칙
document_generator.py           규제 기반 서류 데이터 생성
enhanced_template_pdf_generator.py   양식 좌표 기반 PDF 렌더링
smart_template_mapper.py        양식 필드 ↔ 데이터 매핑
advanced_label_generator.py     다국어 라벨 생성
nutrition_label_generator.py    국가별 영양성분표 생성
label_compliance_checker.py     라벨 규제 준수 검사
customs_excel_matcher.py        통관 거부 사례 Excel 매칭
customs_tfidf_matcher.py        통관 거부 사례 TF-IDF 유사도 검색
customs_real_api.py             관세청 UNI-PASS 연동
kotra_data_collector.py         KOTRA 수집기
mfds_real_api.py                식약처 영양성분 API
project_progress_calculator.py  체크리스트 기반 진행률 자동 계산
project_database.py, models.py  프로젝트/체크리스트 ORM
real_time_regulation_monitor.py 규제 변경 모니터링
free_ai_api_integration.py      HuggingFace / OpenRouter / Ollama 폴백
utils/                          PDF·폰트·다국어 라벨 유틸
templates/, static/             Jinja 화면과 정적 리소스
data/api_samples/               공공 API 응답 샘플 (관세청 · KOTRA · 식약처)
data/food_products_hs_codes.csv 식품 HS 코드 20건 + 4개국 관세율·요건
database_schema.sql             통관사례 · 규제 · 인증 · FAQ 스키마
docs/ARCHITECTURE.md            구조와 설계 결정 상세
```

## 4. 실행 방법

```bash
# 이 저장소를 클론한 폴더에서 (Code 버튼으로 주소를 복사)
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env      # 값을 채웁니다 (아래 환경변수 표 참고)
python wsgi.py            # http://localhost:5000
```

RAG 엔진(FAISS · SentenceTransformers)까지 사용하려면 추가 의존성을 설치합니다.

```bash
pip install -r requirements-rag.txt
```

Docker:

```bash
docker build -t easytrax .
docker run --rm -p 8000:8000 --env-file .env easytrax
```

### 환경변수

| 변수 | 필수 | 설명 |
|---|---|---|
| `SECRET_KEY` | 권장 | Flask 세션 키. 미설정 시 실행 시마다 임의 생성 |
| `DATABASE_URL` | 선택 | SQLAlchemy 접속 URL (기본: SQLite) |
| `DB_HOST` `DB_PORT` `DB_NAME` `DB_USER` `DB_PASSWORD` | 선택 | PostgreSQL 사용 시 개별 지정 (기본값 없음) |
| `GEMINI_API_KEY` | OCR 사용 시 | Google Gemini API 키 |
| `UNIPASS_API_KEY` | 선택 | 관세청 UNI-PASS 서비스 키 |
| `DATA_GO_KR_API_KEY` | 선택 | 공공데이터포털 키 (식약처 API) |
| `UPLOAD_FOLDER` | 선택 | 업로드 경로 (기본 `uploads`) |
| `LOG_LEVEL` | 선택 | 로그 레벨 (기본 `INFO`) |

기능 플래그(`RAG_ENABLED`, `OCR_ENABLED`, `LABEL_GENERATION_ENABLED`,
`PDF_GENERATION_ENABLED`, `HS_CLASSIFIER_ENABLED` 등)로 모듈을 개별적으로 끌 수 있습니다.
자격증명은 **코드에 기본값이 없습니다.** 환경변수가 없으면 해당 기능만 비활성화됩니다.

### 화면 / API 예시

| 구분 | 경로 |
|---|---|
| 화면 | `/` 홈, `/hs-classification` HS 분류, `/label-document-analysis` 라벨·서류 분석, `/document-generation` 서류 생성, `/project-management` 프로젝트 |
| OCR | `POST /api/label-generation/upload` → `POST /api/label-generation/generate` |
| 서류 생성 | `POST /api/document-generation/generate` → `GET /api/document-generation/download/<doc_id>` |
| 준수성 검사 | `POST /api/label-document/compliance-check` |
| AI 지식 검색 | `POST /api/ai-assistant/query` |
| 프로젝트 진행률 | `GET /api/projects`, `POST /api/projects/<id>/progress/auto-calculate` |

## 5. 설계 결정

- **단일 AI 호출이 아니라 폴백 체인** — `ai_modules/ai_router.py`는 Gemini → 로컬 RAG → 무료 API 순으로
  내려갑니다. 외부 API가 죽어도 화면이 멈추지 않게 하려는 선택입니다.
- **하이브리드 검색** — 규제 문서는 "정확한 조문 번호"와 "의미가 비슷한 문장"을 동시에 찾아야 해서
  밀집 벡터 검색과 BM25를 함께 씁니다(`src/rag/blended_rag_engine.py`).
- **OCR 결과를 바로 확정하지 않음** — 추출 신뢰도가 낮으면 사용자 검토·보완 단계로 보냅니다.
  수출 서류는 한 칸 오기입이 통관 거부로 이어지기 때문입니다(`integrated_workflow.py`).
- **양식 PDF의 좌표를 데이터로 관리** — 서류 양식이 바뀌어도 코드가 아니라
  매핑(`smart_template_mapper.py`)만 고치면 되도록 분리했습니다.
- **명시적 실패** — 자격증명·API 키는 환경변수만 받고 기본값을 두지 않습니다. 없으면 기능이 꺼집니다.

## 6. 한계와 다음 단계

- 이 저장소는 공모전·발표용으로 개발한 프로토타입에서 **핵심 소스만 추려 정리한 축약본**입니다.
  대용량 학습 데이터(`.pkl`), 생성된 PDF/라벨 산출물, 백업 스크립트, 배포 실험 파일은 제외했습니다.
- 일부 화면 템플릿(HS 업로드 1단계, AI 응답 페이지)은 원본에도 없어 해당 라우트는 미완성입니다.
- 자동 테스트는 사실상 없습니다. 다음 단계로 OCR 추출 정확도와 서류 생성 결과에 대한
  골든 케이스 테스트를 붙이는 것이 가장 시급합니다.
- 공공 API 키가 없으면 수집기는 샘플 데이터(`data/api_samples/`)로만 동작합니다.

## License

MIT License — 2025 Yang Jiho. See [LICENSE](LICENSE).
