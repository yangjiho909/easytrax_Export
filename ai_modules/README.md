# AI 모듈 (ai_modules/)

질문에 답할 때 **어느 AI 경로를 쓸지 결정하고 실패를 흡수하는 계층**입니다.
모델을 직접 다루는 코드는 각 클라이언트에 있고, 이 폴더는 라우팅과 폴백을 담당합니다.

```
ai_modules/
├── ai_router.py               # Gemini → 로컬 RAG → 무료 API 폴백 체인
├── gemini_client.py           # Gemini 호출 클라이언트
├── local_rag_router.py        # 외부 API 없이 로컬 코퍼스로 답변 (TF-IDF + RAG)
└── postgresql_ai_router.py    # 규제 지식이 적재된 PostgreSQL 기반 검색 + 답변
```

## 폴백 순서

```
Gemini API ──(할당량/장애)──▶ 로컬 RAG ──(인덱스 없음)──▶ 무료 AI API(HF·OpenRouter·Ollama)
                                                              │
                                                    모두 실패 시 규정 안내 문구 반환
```

## 원칙

- **자격증명 기본값 없음** — 접속 정보와 API 키는 환경변수에서만 읽습니다.
  값이 없으면 해당 경로는 조용히 비활성화되고 다음 폴백으로 넘어갑니다.
- **신뢰도 노출** — 어느 경로로 답했는지와 신뢰도를 함께 반환해, 사용자가 근거를 판단할 수 있게 합니다.
- **규정 안내 문구** — 모든 경로가 실패해도 빈손으로 끝내지 않고 공식 확인 채널을 안내합니다.

## 사용 예시

```python
from ai_modules.ai_router import AIAssistantRouter

router = AIAssistantRouter()
result = router.answer("미국 수출 라면 라벨 표시사항", tab_type="regulations")
print(result["answer"])
```
