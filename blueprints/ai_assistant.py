"""
AI 어시스턴트 관련 Blueprint
"""
from flask import Blueprint, render_template, request, jsonify, session
import os
import sys
import json
import logging
from datetime import datetime

# 상위 디렉토리에서 모듈 import
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Blueprint 생성
ai_bp = Blueprint('ai_assistant', __name__, url_prefix='')

# 로거 설정
logger = logging.getLogger(__name__)

# 전역 변수들 (main app에서 설정)
ai_assistant_router = None
rag_engine = None
enhanced_rag_engine = None
gemini_client = None

# 라우트 정의
@ai_bp.route('/ai-assistant')
def ai_assistant():
    """AI_04: AI 지식 어시스턴트 페이지 (탭 기반)"""
    return render_template('pages/ai_assistant.html')

@ai_bp.route('/ai-assistant/response')
def ai_05_response():
    """AI_05: AI 답변 결과 페이지"""
    return render_template('pages/ai_05_response.html')

@ai_bp.route('/api/ai-assistant/query', methods=['POST'])
def api_ai_query():
    """AI 어시스턴트 쿼리 API"""
    query = ''  # 기본값 설정
    tab_type = 'customs'  # 기본값 설정
    
    try:
        # JSON 데이터 파싱 (force=True로 인코딩 문제 해결)
        data = request.get_json(force=True, silent=True)
        if not data:
            data = {}
        
        query = data.get('query', '').strip() or data.get('message', '').strip()
        tab_type = data.get('tab_type', 'customs')  # 'customs' or 'regulations'
        
        if not query:
            return jsonify({'success': False, 'message': '질문을 입력해주세요.'})
        
        logger.info(f"AI 쿼리 수신: [{tab_type}] {query}")
        
        # 0) 향상된 RAG 엔진 우선 시도 (지연 초기화 포함)
        current_enhanced_rag = enhanced_rag_engine
        
        # Enhanced RAG가 없다면 지연 초기화 시도
        if not current_enhanced_rag and '_initialize_enhanced_rag' in globals():
            try:
                current_enhanced_rag = globals()['_initialize_enhanced_rag']()
                if current_enhanced_rag:
                    logger.info("Enhanced RAG 지연 초기화 성공")
                    # 전역 변수도 업데이트
                    globals()['enhanced_rag_engine'] = current_enhanced_rag
            except Exception as e:
                logger.warning(f"Enhanced RAG 지연 초기화 실패: {e}")
        
        if current_enhanced_rag:
            try:
                logger.info("향상된 RAG 엔진 사용 시작")
                enhanced_response = current_enhanced_rag.enhanced_query(query)
                
                logger.info(f"향상된 RAG 응답 생성 성공: 신뢰도 {enhanced_response.confidence_score:.3f}")
                
                return jsonify({
                    'success': True,
                    'data': {
                        'answer': enhanced_response.answer,
                        'tab_type': tab_type,
                        'sources': [
                            {
                                'title': doc.metadata.get('title', '문서'),
                                'content': doc.content[:200] + '...',
                                'score': next((r.score for r in enhanced_response.search_results if r.document.id == doc.id), 0.0)
                            }
                            for doc in enhanced_response.sources[:3]
                        ],
                        'confidence_score': enhanced_response.confidence_score,
                        'processing_time': enhanced_response.processing_time,
                        'analysis': {
                            'intent': enhanced_response.analysis.intent,
                            'keywords': enhanced_response.analysis.keywords,
                            'category': enhanced_response.analysis.category
                        },
                        'reasoning': enhanced_response.reasoning,
                        'is_enhanced': True
                    }
                })
                
            except Exception as e:
                logger.warning(f"향상된 RAG 엔진 실패, 기본 처리로 전환: {e}")
        
        # 1) AI 라우터가 없는 경우 바로 기본 응답 제공 (배포 환경 안정성)
        if not ai_assistant_router and not rag_engine:
            logger.warning("AI 시스템이 초기화되지 않음 - 기본 응답 제공")
            return jsonify({
                'success': True,
                'data': {
                    'answer': f"죄송합니다. AI 시스템이 현재 초기화되지 않았습니다. \\n\\n질문: {query}\\n\\n기본 안내: {'중국 수출 규정' if tab_type == 'customs' else '수출 규제 정보'}에 대한 자세한 정보는 관련 기관에 문의해주세요.",
                    'tab_type': tab_type,
                    'sources': [],
                    'confidence_score': 0.3,
                    'is_fallback': True
                }
            })
            
        # 1) PostgreSQL AI 라우터 시도 (AI 어시스턴트 전용)
        try:
            # tab_type 파라미터 포함하여 호출
            if hasattr(ai_assistant_router, 'answer') and callable(ai_assistant_router.answer):
                routed = ai_assistant_router.answer(query, tab_type)
                if routed and routed.get('answer'):
                    logger.info("AI 라우터를 통한 답변 생성 성공")
                    return jsonify({'success': True, 'data': routed})
            else:
                logger.warning("AI 라우터의 answer 메서드를 찾을 수 없음")
        except Exception as e:
            logger.warning(f"AI 라우터 실패, 향상된 폴백으로 전환: {e}")
            import traceback
            logger.warning(traceback.format_exc())

        # 2) RAG 시스템 사용 
        if rag_engine:
            try:
                # 새로운 RAG 시스템 사용
                if rag_engine != "fallback_rag":
                    if tab_type == 'customs':
                        # 통관거부사례 분석
                        result = rag_engine.query(
                            question=query,
                            filters={'category': 'customs_cases'},
                            top_k=10
                        )
                    else:
                        # 규제정보
                        result = rag_engine.query(
                            question=query,
                            filters={'category': 'regulations'},
                            top_k=10
                        )
                    
                    # RAG 응답에서 타임아웃이나 에러 체크
                    if hasattr(result, 'answer'):
                        if result.answer == "타임아웃 발생":
                            logger.error(f"RAG 타임아웃 발생 - 질문: {query}")
                            return jsonify({
                                'success': False,
                                'error': "타임아웃 발생",
                                'message': "답변 생성에 시간이 너무 오래 걸립니다. 잠시 후 다시 시도해주세요.",
                                'processing_time': getattr(result, 'processing_time', 30.0)
                            })
                        elif "처리 중 오류 발생" in result.answer:
                            logger.error(f"RAG 처리 오류 - 질문: {query}, 응답: {result.answer}")
                            return jsonify({
                                'success': False,
                                'error': "처리 오류",
                                'message': result.answer,
                                'processing_time': getattr(result, 'processing_time', 0.0)
                            })
                    
                    # RAG 응답 처리 - 검색 결과에서 답변 생성
                    if hasattr(result, 'answer') and result.answer:
                        logger.info("RAG 엔진을 통한 답변 생성 성공")
                        
                        # 소스 정보 처리
                        sources = []
                        if hasattr(result, 'source_documents') and result.source_documents:
                            for doc in result.source_documents[:5]:  # 최대 5개 소스
                                source_info = {
                                    'content': doc.page_content[:200] + "..." if len(doc.page_content) > 200 else doc.page_content,
                                    'metadata': doc.metadata if hasattr(doc, 'metadata') else {}
                                }
                                sources.append(source_info)
                        
                        return jsonify({
                            'success': True,
                            'data': {
                                'answer': result.answer,
                                'tab_type': tab_type,
                                'sources': sources,
                                'confidence_score': getattr(result, 'confidence_score', 0.8),
                                'processing_time': getattr(result, 'processing_time', 0.0)
                            }
                        })
                    else:
                        logger.warning("RAG 엔진 응답이 비어있음")
                        
            except Exception as e:
                logger.warning(f"RAG 엔진 실패: {e}")
                import traceback
                logger.warning(traceback.format_exc())
        
        # 3) 폴백: 기본 응답
        fallback_answers = {
            'customs': f"질문: {query}\\n\\n죄송합니다. 현재 AI 시스템에 일시적인 문제가 있습니다. 중국 수출 통관 관련 문의는 다음을 참고해주세요:\\n\\n1. 중국 세관총서(customs.gov.cn)\\n2. KOTRA 중국 무역관\\n3. 관세청 수출지원센터\\n\\n구체적인 상황에 대해서는 전문 컨설턴트와 상담하시기 바랍니다.",
            'regulations': f"질문: {query}\\n\\n죄송합니다. 현재 AI 시스템에 일시적인 문제가 있습니다. 수출 규제 정보는 다음을 참고해주세요:\\n\\n1. 산업통상자원부 수출통제시스템\\n2. KOTRA 해외시장정보\\n3. 각국 정부 공식 규제 사이트\\n\\n최신 규제 정보는 반드시 공식 채널을 통해 확인하시기 바랍니다."
        }
        
        return jsonify({
            'success': True,
            'data': {
                'answer': fallback_answers.get(tab_type, fallback_answers['customs']),
                'tab_type': tab_type,
                'sources': [],
                'confidence_score': 0.3,
                'is_fallback': True
            }
        })
        
    except Exception as e:
        logger.error(f"AI 어시스턴트 API 오류: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({
            'success': False,
            'message': f'처리 중 오류가 발생했습니다: {str(e)}'
        })

@ai_bp.route('/api/ask', methods=['POST'])
def api_ask():
    """간단한 AI 질문 API (호환성 유지용)"""
    try:
        data = request.get_json()
        if not data or 'message' not in data:
            return jsonify({'success': False, 'message': '질문을 입력해주세요.'})
        
        query = data['message'].strip()
        if not query:
            return jsonify({'success': False, 'message': '질문을 입력해주세요.'})
        
        # 기본 AI 어시스턴트 쿼리로 리다이렉트
        return api_ai_query()
        
    except Exception as e:
        logger.error(f"API ask 오류: {e}")
        return jsonify({
            'success': False,
            'message': f'처리 중 오류가 발생했습니다: {str(e)}'
        })

@ai_bp.route('/ai-knowledge')
def ai_knowledge():
    """AI 지식 베이스 페이지"""
    return render_template('pages/ai_knowledge.html')

@ai_bp.route('/api/ai-assistant/query-simple', methods=['POST'])
def api_ai_query_simple():
    """간단한 AI 어시스턴트 쿼리 API"""
    try:
        data = request.get_json()
        if not data or 'query' not in data:
            return jsonify({'error': '질문을 입력해주세요.'})
        
        query = data['query'].strip()
        if not query:
            return jsonify({'error': '질문을 입력해주세요.'})
        
        # 기본 응답 (실제 AI 엔진이 없을 때)
        response = f"질문: {query}\\n\\n죄송합니다. AI 시스템이 현재 초기화되지 않아 기본 응답을 제공합니다. 구체적인 수출 관련 문의는 KOTRA나 관세청에 문의해주세요."
        
        return jsonify({
            'response': response,
            'timestamp': datetime.now().isoformat()
        })
        
    except Exception as e:
        logger.error(f"AI 간단 쿼리 오류: {e}")
        return jsonify({'error': f'처리 중 오류가 발생했습니다: {str(e)}'})

# Blueprint 초기화 함수
def init_ai_blueprint(app_ai_assistant_router=None, app_rag_engine=None, app_gemini_client=None):
    """Blueprint 초기화 - main app에서 호출하여 전역 변수들을 설정"""
    global ai_assistant_router, rag_engine, enhanced_rag_engine, gemini_client
    
    ai_assistant_router = app_ai_assistant_router
    rag_engine = app_rag_engine
    gemini_client = app_gemini_client
    
    # 향상된 RAG 엔진 초기화 (지연 초기화 지원)
    def initialize_enhanced_rag():
        """Enhanced RAG를 지연 초기화"""
        from flask import current_app
        
        # Flask app의 지연 초기화된 RAG 사용
        if hasattr(current_app, 'initialize_rag'):
            try:
                app_rag = current_app.initialize_rag()
                if app_rag and gemini_client:
                    from src.rag.enhanced_rag_engine import EnhancedRAGEngine
                    return EnhancedRAGEngine(app_rag, gemini_client)
            except Exception as e:
                logger.warning(f"지연 Enhanced RAG 초기화 실패: {e}")
        
        # 기존 방식으로 폴백
        if app_rag_engine and app_gemini_client:
            try:
                from src.rag.enhanced_rag_engine import EnhancedRAGEngine
                return EnhancedRAGEngine(app_rag_engine, app_gemini_client)
            except Exception as e:
                logger.warning(f"Enhanced RAG 초기화 실패: {e}")
        
        return None
    
    # 초기 시도
    enhanced_rag_engine = initialize_enhanced_rag()
    
    # 지연 초기화를 위한 함수 저장
    globals()['_initialize_enhanced_rag'] = initialize_enhanced_rag
    
    if enhanced_rag_engine:
        logger.info("향상된 RAG 엔진 초기화 완료")
    else:
        logger.warning("향상된 RAG 엔진 초기화 지연됨 - 첫 요청시 재시도")
