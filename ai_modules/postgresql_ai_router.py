#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
🚀 PostgreSQL RAG 기반 AI 라우터
- 완성된 PostgreSQL RAG 시스템을 메인 앱에 통합
- Gemini 2.5 Pro + PostgreSQL 데이터베이스 연동
- 배포 환경에서 완전 동작하도록 설계
"""

import os
import json
import logging
import psycopg2
import psycopg2.extras
from datetime import datetime
from typing import Dict, Any, List, Optional
import traceback

# Gemini API 임포트
try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False

logger = logging.getLogger(__name__)

class PostgreSQLRAGRouter:
    """PostgreSQL RAG 기반 AI 어시스턴트 라우터"""
    
    def __init__(self):
        # 접속 정보는 환경변수로만 주입합니다. (기본값 없음)
        self.db_config = {
            'host': os.environ.get('DB_HOST'),
            'port': int(os.environ.get('DB_PORT', 5432)),
            'database': os.environ.get('DB_NAME'),
            'user': os.environ.get('DB_USER'),
            'password': os.environ.get('DB_PASSWORD')
        }
        
        self.gemini_api_key = os.environ.get('GEMINI_API_KEY')
        self.gemini_ready = False
        self.db_available = False
        
        # Gemini API 초기화
        if GEMINI_AVAILABLE and self.gemini_api_key:
            try:
                genai.configure(api_key=self.gemini_api_key)
                self.model = genai.GenerativeModel('gemini-1.5-flash-8b')
                self.gemini_ready = True
                logger.info("OK Gemini API 초기화 성공")
            except Exception as e:
                logger.error(f"FAIL Gemini API 초기화 실패: {e}")
        
        # 데이터베이스 연결 테스트
        self._test_db_connection()
        
        # 테이블 초기화 (필요시)
        if self.db_available:
            self._ensure_tables()
    
    def _test_db_connection(self):
        """데이터베이스 연결 테스트"""
        try:
            conn = psycopg2.connect(**self.db_config)
            conn.close()
            self.db_available = True
            logger.info("OK PostgreSQL 연결 성공")
        except Exception as e:
            self.db_available = False
            logger.error(f"FAIL PostgreSQL 연결 실패: {e}")
    
    def _ensure_tables(self):
        """필요한 테이블 생성 (없는 경우)"""
        try:
            conn = psycopg2.connect(**self.db_config)
            with conn.cursor() as cur:
                # customs_rejection_cases 테이블
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS customs_rejection_cases (
                        id SERIAL PRIMARY KEY,
                        country VARCHAR(100),
                        product_name VARCHAR(200),
                        rejection_reason TEXT,
                        regulation_violated VARCHAR(200),
                        case_date DATE,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    );
                """)
                
                # regulations 테이블
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS regulations (
                        id SERIAL PRIMARY KEY,
                        country VARCHAR(100),
                        regulation_name VARCHAR(200),
                        regulation_code VARCHAR(100),
                        description TEXT,
                        requirements TEXT,
                        last_updated DATE,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    );
                """)
                
                # certifications 테이블
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS certifications (
                        id SERIAL PRIMARY KEY,
                        country VARCHAR(100),
                        certification_name VARCHAR(200),
                        requirements TEXT,
                        processing_time VARCHAR(100),
                        cost_range VARCHAR(100),
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    );
                """)
                
                # user_queries 테이블
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS user_queries (
                        id SERIAL PRIMARY KEY,
                        question TEXT,
                        tab_category VARCHAR(50),
                        ip_address VARCHAR(50),
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    );
                """)
                
                conn.commit()
                logger.info("OK 테이블 구조 확인/생성 완료")
            conn.close()
        except Exception as e:
            logger.error(f"FAIL 테이블 생성 실패: {e}")
    
    def get_connection(self):
        """데이터베이스 연결 획득"""
        if not self.db_available:
            return None
        try:
            return psycopg2.connect(**self.db_config)
        except Exception as e:
            logger.error(f"DB 연결 실패: {e}")
            return None
    
    def search_customs_cases(self, query, country=None, limit=10):
        """통관 거부 사례 검색"""
        conn = self.get_connection()
        if not conn:
            return []
        
        try:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                if country:
                    sql = """
                    SELECT * FROM customs_rejection_cases 
                    WHERE country ILIKE %s AND 
                          (product_name ILIKE %s OR rejection_reason ILIKE %s)
                    ORDER BY case_date DESC NULLS LAST
                    LIMIT %s
                    """
                    cur.execute(sql, (f'%{country}%', f'%{query}%', f'%{query}%', limit))
                else:
                    sql = """
                    SELECT * FROM customs_rejection_cases 
                    WHERE product_name ILIKE %s OR rejection_reason ILIKE %s OR country ILIKE %s
                    ORDER BY case_date DESC NULLS LAST
                    LIMIT %s
                    """
                    cur.execute(sql, (f'%{query}%', f'%{query}%', f'%{query}%', limit))
                
                return cur.fetchall()
        except Exception as e:
            logger.error(f"통관 사례 검색 실패: {e}")
            return []
        finally:
            conn.close()
    
    def search_regulations(self, query, country=None, limit=10):
        """규제 정보 검색"""
        conn = self.get_connection()
        if not conn:
            return []
        
        try:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                if country:
                    sql = """
                    SELECT * FROM regulations 
                    WHERE country ILIKE %s AND 
                          (regulation_name ILIKE %s OR description ILIKE %s OR requirements ILIKE %s)
                    ORDER BY last_updated DESC NULLS LAST
                    LIMIT %s
                    """
                    cur.execute(sql, (f'%{country}%', f'%{query}%', f'%{query}%', f'%{query}%', limit))
                else:
                    sql = """
                    SELECT * FROM regulations 
                    WHERE regulation_name ILIKE %s OR description ILIKE %s OR requirements ILIKE %s OR country ILIKE %s
                    ORDER BY last_updated DESC NULLS LAST
                    LIMIT %s
                    """
                    cur.execute(sql, (f'%{query}%', f'%{query}%', f'%{query}%', f'%{query}%', limit))
                
                return cur.fetchall()
        except Exception as e:
            logger.error(f"규제 정보 검색 실패: {e}")
            return []
        finally:
            conn.close()
    
    def search_certifications(self, query, country=None, limit=5):
        """인증 정보 검색"""
        conn = self.get_connection()
        if not conn:
            return []
        
        try:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                if country:
                    sql = """
                    SELECT * FROM certifications 
                    WHERE country ILIKE %s AND 
                          (certification_name ILIKE %s OR requirements ILIKE %s)
                    ORDER BY created_at DESC
                    LIMIT %s
                    """
                    cur.execute(sql, (f'%{country}%', f'%{query}%', f'%{query}%', limit))
                else:
                    sql = """
                    SELECT * FROM certifications 
                    WHERE certification_name ILIKE %s OR requirements ILIKE %s OR country ILIKE %s
                    ORDER BY created_at DESC
                    LIMIT %s
                    """
                    cur.execute(sql, (f'%{query}%', f'%{query}%', f'%{query}%', limit))
                
                return cur.fetchall()
        except Exception as e:
            logger.error(f"인증 정보 검색 실패: {e}")
            return []
        finally:
            conn.close()
    
    def log_user_query(self, question, tab, ip_address=None):
        """사용자 질문 로그 저장"""
        conn = self.get_connection()
        if not conn:
            return
        
        try:
            with conn.cursor() as cur:
                sql = """
                INSERT INTO user_queries (question, tab_category, ip_address, created_at)
                VALUES (%s, %s, %s, %s)
                """
                cur.execute(sql, (question, tab, ip_address, datetime.now()))
                conn.commit()
        except Exception as e:
            logger.error(f"사용자 질문 로그 저장 실패: {e}")
        finally:
            conn.close()
    
    def extract_country_from_query(self, query):
        """질문에서 국가명 추출"""
        countries = ['중국', '미국', '일본', '베트남', '태국', '인도네시아', 'EU', '유럽연합']
        for country in countries:
            if country in query:
                return country
        return None
    
    def generate_ai_response(self, tab, question, db_results):
        """Gemini AI 기반 답변 생성"""
        customs_cases = db_results.get('customs_cases', [])
        regulations = db_results.get('regulations', [])
        certifications = db_results.get('certifications', [])
        
        context_data = {
            'customs_cases_count': len(customs_cases),
            'regulations_count': len(regulations),
            'certifications_count': len(certifications)
        }
        
        if self.gemini_ready:
            try:
                prompt = f"""
당신은 한국의 수출입 전문가입니다. 다음 질문에 대해 데이터베이스 검색 결과를 바탕으로 정확하고 실용적인 답변을 제공해주세요.

질문: {question}
분야: {'통관 거부 사례' if tab == 'customs' else '수출입 규제 정보'}

검색 결과 요약:
- 통관 거부 사례: {context_data['customs_cases_count']}건
- 관련 규제: {context_data['regulations_count']}건  
- 관련 인증: {context_data['certifications_count']}건

구체적 데이터:
{json.dumps(db_results, ensure_ascii=False, indent=2, default=str)}

답변 요구사항:
1. 구체적인 사례와 수치 포함
2. 실제 규정 및 법률 근거 제시
3. 실무적 해결방안 제안
4. 추가 주의사항 및 연락처

답변 형식: 마크다운 형식으로 구조화하여 작성
"""
                
                response = self.model.generate_content(prompt)
                
                return {
                    'answer': response.text,
                    'sources': [
                        {'title': 'KATI 통관거부사례 DB', 'description': f'{context_data["customs_cases_count"]}건 검색'},
                        {'title': 'KATI 규제정보 DB', 'description': f'{context_data["regulations_count"]}건 검색'},
                        {'title': 'AI 분석 답변', 'description': 'Gemini 2.5 Pro 모델 기반'}
                    ]
                }
                
            except Exception as e:
                logger.error(f"Gemini API 오류: {e}")
                # 폴백으로 규칙 기반 답변 사용
        
        # 폴백: 규칙 기반 답변
        return self._generate_fallback_response(tab, question, db_results)
    
    def _generate_fallback_response(self, tab, question, db_results):
        """폴백 규칙 기반 답변 생성"""
        answer_parts = []
        sources = []
        
        customs_cases = db_results.get('customs_cases', [])
        regulations = db_results.get('regulations', [])
        certifications = db_results.get('certifications', [])
        
        if not customs_cases and not regulations and not certifications:
            return {
                'answer': f"""죄송합니다. "{question}"에 대한 구체적인 정보를 데이터베이스에서 찾지 못했습니다.

더 구체적인 검색어를 사용해보세요:
• 국가명 포함 (예: 중국, 미국, 베트남)
• 구체적인 제품명 (예: 김치, 라면, 화장품)
• 특정 규정명 (예: FDA, HACCP, ISO)

전문가 상담:
• KOTRA 수출상담센터: 1566-5114
• 관세청 종합상담: 125""",
                'sources': []
            }
        
        # 통관 거부 사례
        if customs_cases:
            answer_parts.append("## 관련 통관 거부 사례")
            for i, case in enumerate(customs_cases[:5]):
                answer_parts.append(f"""
**사례 {i+1}: {case.get('country', '미상')} - {case.get('product_name', '제품명 없음')}**
• 거부 원인: {case.get('rejection_reason', '원인 정보 없음')}
• 위반 규정: {case.get('regulation_violated', '규정 정보 없음')}
• 발생 시기: {case.get('case_date', '날짜 미상')}
""")
            
            sources.append({
                'title': '통관 거부 사례 DB',
                'description': f'{len(customs_cases)}건의 실제 거부 사례'
            })
        
        # 규제 정보
        if regulations:
            answer_parts.append("\n## 관련 규제 정보")
            for i, reg in enumerate(regulations[:3]):
                answer_parts.append(f"""
**규제 {i+1}: {reg.get('regulation_name', '규제명 없음')}**
• 국가: {reg.get('country', '미상')}
• 규제 코드: {reg.get('regulation_code', '코드 없음')}
• 요구사항: {reg.get('requirements', '요구사항 정보 없음')[:200]}...
""")
            
            sources.append({
                'title': '규제 정보 DB',
                'description': f'{len(regulations)}건의 관련 규제'
            })
        
        return {
            'answer': '\n'.join(answer_parts),
            'sources': sources
        }
    
    def answer(self, query: str, tab_type: str) -> Dict[str, Any]:
        """메인 질의응답 메서드 (기존 인터페이스 호환)"""
        try:
            # 사용자 질문 로그 저장
            self.log_user_query(query, tab_type)
            
            # 국가 추출
            country = self.extract_country_from_query(query)
            
            # 데이터베이스 검색
            db_results = {}
            
            if tab_type == 'customs':
                # 통관 거부 사례 중심 검색
                db_results['customs_cases'] = self.search_customs_cases(query, country, limit=10)
                db_results['regulations'] = self.search_regulations(query, country, limit=5)
            else:
                # 규제 정보 중심 검색
                db_results['regulations'] = self.search_regulations(query, country, limit=10)
                db_results['certifications'] = self.search_certifications(query, country, limit=5)
                db_results['customs_cases'] = self.search_customs_cases(query, country, limit=3)
            
            # AI 답변 생성
            answer_data = self.generate_ai_response(tab_type, query, db_results)
            
            return {
                'answer': answer_data['answer'],
                'confidence_score': 0.8 if self.gemini_ready else 0.6,
                'sources': answer_data['sources'],
                'tab_type': tab_type,
                'provider': 'postgresql_gemini' if self.gemini_ready else 'postgresql_fallback'
            }
            
        except Exception as e:
            logger.error(f"AI 답변 생성 실패: {e}")
            logger.error(traceback.format_exc())
            return {
                'answer': 'AI 시스템 오류가 발생했습니다. 잠시 후 다시 시도해주세요.',
                'confidence_score': 0.1,
                'sources': [],
                'tab_type': tab_type,
                'provider': 'error'
            }
    
    def health_check(self):
        """시스템 상태 확인"""
        return {
            'database': 'available' if self.db_available else 'unavailable',
            'gemini_api': 'available' if self.gemini_ready else 'unavailable',
            'status': 'healthy' if (self.db_available and self.gemini_ready) else 'degraded'
        }