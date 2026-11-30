#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
🚀 무료 AI API 통합 자연어 생성 엔진
- HuggingFace Inference API (무료)
- OpenRouter (무료 크레딧)
- Ollama (로컬 실행)
- 통관 거부사례 분석 및 리스크 평가
"""

import requests
import json
import time
import logging
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
import os

# 로깅 설정
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class AIAnalysisResult:
    """AI 분석 결과"""
    summary: str
    risk_score: float
    key_issues: List[str]
    recommendations: List[str]
    confidence: float
    source: str

class FreeAIIntegration:
    """무료 AI API 통합 클래스"""
    
    def __init__(self):
        # HuggingFace Inference API (무료)
        self.hf_api_url = "https://api-inference.huggingface.co/models"
        self.hf_token = os.getenv("HF_TOKEN", "")  # 환경변수에서 토큰 가져오기
        
        # OpenRouter (무료 크레딧)
        self.openrouter_url = "https://openrouter.ai/api/v1/chat/completions"
        self.openrouter_key = os.getenv("OPENROUTER_KEY", "")
        
        # 사용 가능한 모델들
        self.available_models = self._check_available_models()
    
    def _check_available_models(self) -> Dict[str, bool]:
        """사용 가능한 모델 확인"""
        models = {
            "huggingface": bool(self.hf_token),
            "openrouter": bool(self.openrouter_key),
            "ollama": self._check_ollama_availability()
        }
        
        logger.info(f"사용 가능한 AI 모델: {models}")
        return models
    
    def _check_ollama_availability(self) -> bool:
        """Ollama 로컬 실행 가능 여부 확인"""
        try:
            response = requests.get("http://localhost:11434/api/tags", timeout=5)
            return response.status_code == 200
        except:
            return False
    
    def analyze_customs_risk_with_ai(self, 
                                   user_query: str, 
                                   customs_cases: List[Dict],
                                   product_info: Dict) -> AIAnalysisResult:
        """AI를 활용한 통관 리스크 분석"""
        
        # 분석 프롬프트 생성
        prompt = self._create_analysis_prompt(user_query, customs_cases, product_info)
        
        # AI 모델별로 분석 시도
        ai_results = []
        
        # 1. HuggingFace Inference API 시도
        if self.available_models["huggingface"]:
            try:
                hf_result = self._analyze_with_huggingface(prompt)
                if hf_result:
                    ai_results.append(hf_result)
            except Exception as e:
                logger.warning(f"HuggingFace API 오류: {e}")
        
        # 2. OpenRouter API 시도
        if self.available_models["openrouter"]:
            try:
                or_result = self._analyze_with_openrouter(prompt)
                if or_result:
                    ai_results.append(or_result)
            except Exception as e:
                logger.warning(f"OpenRouter API 오류: {e}")
        
        # 3. Ollama 로컬 시도
        if self.available_models["ollama"]:
            try:
                ollama_result = self._analyze_with_ollama(prompt)
                if ollama_result:
                    ai_results.append(ollama_result)
            except Exception as e:
                logger.warning(f"Ollama API 오류: {e}")
        
        # 결과 통합 및 반환
        if ai_results:
            return self._integrate_ai_results(ai_results)
        else:
            # AI API 사용 불가 시 기본 분석 반환
            return self._fallback_analysis(user_query, customs_cases, product_info)
    
    def _create_analysis_prompt(self, 
                               user_query: str, 
                               customs_cases: List[Dict],
                               product_info: Dict) -> str:
        """AI 분석을 위한 프롬프트 생성"""
        
        prompt = f"""
당신은 수출 통관 전문가입니다. 다음 정보를 바탕으로 통관 리스크를 분석하고 개선 방안을 제시해주세요.

사용자 문의: {user_query}

제품 정보:
- 제품명: {product_info.get('name', '알 수 없음')}
- HS코드: {product_info.get('hs_code', '알 수 없음')}
- 수출국: {product_info.get('export_country', '알 수 없음')}
- 수입국: {product_info.get('import_country', '알 수 없음')}

유사 통관 거부사례 ({len(customs_cases)}건):
"""
        
        for i, case in enumerate(customs_cases[:5], 1):
            prompt += f"""
사례 {i}:
- 품목: {case.get('품목', '알 수 없음')}
- 원산지: {case.get('원산지', '알 수 없음')}
- 수입국: {case.get('수입국', '알 수 없음')}
- 문제사유: {case.get('문제사유', '알 수 없음')}
- 조치사항: {case.get('조치사항', '알 수 없음')}
- 유사도: {case.get('유사도', 0):.3f}
"""
        
        prompt += """
다음 형식으로 분석 결과를 제공해주세요:

📊 리스크 분석 요약:
[전체적인 리스크 수준과 주요 문제점 요약]

🎯 주요 문제점:
- [문제점 1]
- [문제점 2]
- [문제점 3]

🛠️ 개선 방안:
- [방안 1]
- [방안 2]
- [방안 3]

⚠️ 주의사항:
[특별히 주의해야 할 점들]

리스크 점수: [0-100점, 높을수록 위험]
신뢰도: [0-100%, AI 분석의 신뢰도]
"""
        
        return prompt
    
    def _analyze_with_huggingface(self, prompt: str) -> Optional[Dict]:
        """HuggingFace Inference API로 분석"""
        try:
            # 한국어에 특화된 모델 사용
            model_name = "beomi/KoAlpaca-Polyglot-12.8B"
            
            headers = {"Authorization": f"Bearer {self.hf_token}"}
            payload = {
                "inputs": prompt,
                "parameters": {
                    "max_length": 1000,
                    "temperature": 0.7,
                    "do_sample": True
                }
            }
            
            response = requests.post(
                f"{self.hf_api_url}/{model_name}",
                headers=headers,
                json=payload,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                return {
                    "text": result[0]["generated_text"],
                    "source": "HuggingFace",
                    "confidence": 0.8
                }
            
        except Exception as e:
            logger.error(f"HuggingFace API 오류: {e}")
        
        return None
    
    def _analyze_with_openrouter(self, prompt: str) -> Optional[Dict]:
        """OpenRouter API로 분석"""
        try:
            headers = {
                "Authorization": f"Bearer {self.openrouter_key}",
                "Content-Type": "application/json"
            }
            
            payload = {
                "model": "anthropic/claude-3-haiku",  # 무료 크레딧으로 사용 가능
                "messages": [
                    {"role": "system", "content": "당신은 수출 통관 전문가입니다."},
                    {"role": "user", "content": prompt}
                ],
                "max_tokens": 1000,
                "temperature": 0.7
            }
            
            response = requests.post(
                self.openrouter_url,
                headers=headers,
                json=payload,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                return {
                    "text": result["choices"][0]["message"]["content"],
                    "source": "OpenRouter",
                    "confidence": 0.9
                }
            
        except Exception as e:
            logger.error(f"OpenRouter API 오류: {e}")
        
        return None
    
    def _analyze_with_ollama(self, prompt: str) -> Optional[Dict]:
        """Ollama 로컬 모델로 분석"""
        try:
            payload = {
                "model": "llama2",  # 또는 "qwen2.5:7b" 등
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.7,
                    "num_predict": 1000
                }
            }
            
            response = requests.post(
                "http://localhost:11434/api/generate",
                json=payload,
                timeout=60
            )
            
            if response.status_code == 200:
                result = response.json()
                return {
                    "text": result["response"],
                    "source": "Ollama",
                    "confidence": 0.7
                }
            
        except Exception as e:
            logger.error(f"Ollama API 오류: {e}")
        
        return None
    
    def _integrate_ai_results(self, ai_results: List[Dict]) -> AIAnalysisResult:
        """여러 AI 결과를 통합"""
        
        # 가장 신뢰도 높은 결과 선택
        best_result = max(ai_results, key=lambda x: x.get("confidence", 0))
        
        # 텍스트 파싱 및 구조화
        parsed_result = self._parse_ai_response(best_result["text"])
        
        return AIAnalysisResult(
            summary=parsed_result.get("summary", "AI 분석 결과를 파싱할 수 없습니다."),
            risk_score=parsed_result.get("risk_score", 50.0),
            key_issues=parsed_result.get("key_issues", []),
            recommendations=parsed_result.get("recommendations", []),
            confidence=best_result.get("confidence", 0.7),
            source=best_result.get("source", "Unknown")
        )
    
    def _parse_ai_response(self, ai_text: str) -> Dict:
        """AI 응답 텍스트를 구조화된 데이터로 파싱"""
        
        result = {
            "summary": "",
            "risk_score": 50.0,
            "key_issues": [],
            "recommendations": [],
            "warnings": []
        }
        
        try:
            # 간단한 파싱 로직
            lines = ai_text.split('\n')
            current_section = ""
            
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                
                # 섹션 헤더 확인
                if "📊 리스크 분석 요약:" in line:
                    current_section = "summary"
                elif "🎯 주요 문제점:" in line:
                    current_section = "issues"
                elif "🛠️ 개선 방안:" in line:
                    current_section = "recommendations"
                elif "⚠️ 주의사항:" in line:
                    current_section = "warnings"
                elif "리스크 점수:" in line:
                    # 점수 추출
                    try:
                        score_text = line.split(":")[1].strip()
                        score = float(score_text.replace("점", "").replace(",", ""))
                        result["risk_score"] = min(max(score, 0), 100)
                    except:
                        pass
                else:
                    # 내용 파싱
                    if current_section == "summary" and line and not line.startswith("-"):
                        result["summary"] += line + " "
                    elif current_section == "issues" and line.startswith("-"):
                        issue = line.replace("-", "").strip()
                        if issue:
                            result["key_issues"].append(issue)
                    elif current_section == "recommendations" and line.startswith("-"):
                        rec = line.replace("-", "").strip()
                        if rec:
                            result["recommendations"].append(rec)
                    elif current_section == "warnings" and line.startswith("-"):
                        warning = line.replace("-", "").strip()
                        if warning:
                            result["warnings"].append(warning)
            
            # 요약 정리
            result["summary"] = result["summary"].strip()
            
        except Exception as e:
            logger.error(f"AI 응답 파싱 오류: {e}")
        
        return result
    
    def _fallback_analysis(self, 
                           user_query: str, 
                           customs_cases: List[Dict],
                           product_info: Dict) -> AIAnalysisResult:
        """AI API 사용 불가 시 기본 분석"""
        
        # 기본 리스크 점수 계산
        risk_score = 50.0
        if customs_cases:
            avg_similarity = sum(case.get("유사도", 0) for case in customs_cases) / len(customs_cases)
            risk_score = min(100, avg_similarity * 100 + 30)
        
        # 기본 문제점 추출
        key_issues = []
        if customs_cases:
            for case in customs_cases[:3]:
                problem = case.get("문제사유", "")
                if problem and len(problem) > 10:
                    key_issues.append(problem[:100] + "...")
        
        return AIAnalysisResult(
            summary=f"AI 분석을 사용할 수 없어 기본 분석을 제공합니다. {len(customs_cases)}건의 유사 사례를 발견했습니다.",
            risk_score=risk_score,
            key_issues=key_issues,
            recommendations=[
                "• 제품 라벨에 원산지, 성분, 유통기한을 명확히 표기하세요",
                "• 필요한 인증서류를 사전에 준비하고 검토하세요",
                "• 제품 성분이 수입국 기준에 맞는지 확인하세요"
            ],
            confidence=0.5,
            source="Fallback Analysis"
        )

# 사용 예시
if __name__ == "__main__":
    # 환경변수 설정 (실제 사용시)
    # os.environ["HF_TOKEN"] = "your_huggingface_token"
    # os.environ["OPENROUTER_KEY"] = "your_openrouter_key"
    
    ai_integration = FreeAIIntegration()
    
    # 테스트 데이터
    test_cases = [
        {
            "품목": "라면",
            "원산지": "한국",
            "수입국": "미국",
            "문제사유": "라벨에 원산지 표기가 불분명함",
            "조치사항": "반송",
            "유사도": 0.85
        }
    ]
    
    test_product = {
        "name": "라면",
        "hs_code": "1902.30",
        "export_country": "한국",
        "import_country": "미국"
    }
    
    # AI 분석 실행
    result = ai_integration.analyze_customs_risk_with_ai(
        "한국산 라면을 미국으로 수출하려고 합니다",
        test_cases,
        test_product
    )
    
    print("🤖 AI 분석 결과:")
    print(f"요약: {result.summary}")
    print(f"리스크 점수: {result.risk_score:.1f}/100")
    print(f"주요 문제점: {len(result.key_issues)}개")
    print(f"개선 방안: {len(result.recommendations)}개")
    print(f"신뢰도: {result.confidence:.1%}")
    print(f"출처: {result.source}")
