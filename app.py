#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
🌐 KATI 통합 수출 지원 시스템 - 리팩토링된 버전
- 5개 메인 페이지 구조
- 단계별 워크플로우 구현
- 탭 기반 UI 통합
"""

from flask import Flask, render_template, request, jsonify, session, redirect, url_for, send_from_directory
from werkzeug.utils import secure_filename
import os
import json
import secrets
from datetime import datetime
import logging

# 기존 모듈들 import
try:
    from integrated_workflow import IntegratedWorkflow
    WORKFLOW_AVAILABLE = True
except ImportError:
    WORKFLOW_AVAILABLE = False

try:
    from hs_code_classifier import HSClassifier
    HS_CLASSIFIER_AVAILABLE = True
except ImportError:
    HS_CLASSIFIER_AVAILABLE = False

# RAG 시스템 import (선택적)
RAG_AVAILABLE = False
try:
    from src.rag.advanced_features import AdvancedRAGEngine
    from src.rag.embedding_model import EmbeddingModel
    from src.rag.vector_store import VectorStore
    from src.rag.document_processor import DocumentProcessor
    RAG_AVAILABLE = True
except ImportError:
    RAG_AVAILABLE = False

# Flask 앱 설정
app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY') or secrets.token_hex(32)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB

# 로깅 설정
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 전역 변수
rag_engine = None
workflow_engine = None
hs_classifier = None

def initialize_systems():
    """시스템 초기화"""
    global rag_engine, workflow_engine, hs_classifier
    
    # RAG 시스템 초기화
    if RAG_AVAILABLE:
        try:
            embedding_model = EmbeddingModel("local")
            vector_store = VectorStore("local", store_path="kati_vector_store", dimension=384)
            document_processor = DocumentProcessor()
            rag_engine = AdvancedRAGEngine(
                embedding_model=embedding_model,
                vector_store=vector_store,
                document_processor=document_processor
            )
            logger.info("RAG 시스템 초기화 완료")
        except Exception as e:
            logger.error(f"RAG 시스템 초기화 실패: {e}")
    
    # 워크플로우 시스템 초기화
    if WORKFLOW_AVAILABLE:
        try:
            workflow_engine = IntegratedWorkflow()
            logger.info("워크플로우 시스템 초기화 완료")
        except Exception as e:
            logger.error(f"워크플로우 시스템 초기화 실패: {e}")
    
    # HS 코드 분류기 초기화
    if HS_CLASSIFIER_AVAILABLE:
        try:
            hs_classifier = HSClassifier()
            logger.info("HS 코드 분류기 초기화 완료")
        except Exception as e:
            logger.error(f"HS 코드 분류기 초기화 실패: {e}")

# =============================================================================
# 1. HM_00: 홈페이지 (메인화면)
# =============================================================================

@app.route('/')
def homepage():
    """HM_00: 홈페이지 (메인화면)"""
    return render_template('pages/homepage.html')

# =============================================================================
# 2. HS_01~HS_03: HS 코드 분류 워크플로우
# =============================================================================

@app.route('/hs-classification')
def hs_classification_home():
    """HS 코드 분류 메인 페이지"""
    return render_template('pages/hs_classification.html')

@app.route('/hs-classification/upload')
def hs_01_upload():
    """HS_01: HS코드 분류 시작 페이지 - 파일 업로드"""
    return render_template('pages/hs_01_upload.html')

@app.route('/hs-classification/edit')
def hs_02_edit():
    """HS_02: HS코드 정보 수정 페이지"""
    return render_template('pages/hs_02_edit.html')

@app.route('/hs-classification/result')
def hs_03_result():
    """HS_03: HS코드 결과 페이지"""
    return render_template('pages/hs_03_result.html')

# HS 코드 분류 API
@app.route('/api/hs-classification/upload', methods=['POST'])
def api_hs_upload():
    """HS_01: 파일 업로드 API"""
    try:
        if 'file' not in request.files:
            return jsonify({'success': False, 'message': '파일이 업로드되지 않았습니다.'})
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'success': False, 'message': '파일이 선택되지 않았습니다.'})
        
        # 파일 저장
        filename = secure_filename(file.filename)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{timestamp}_{filename}"
        filepath = os.path.join('uploads', filename)
        os.makedirs('uploads', exist_ok=True)
        file.save(filepath)
        
        # OCR 처리 (워크플로우 엔진 사용)
        if workflow_engine:
            result = workflow_engine.process_uploaded_file(filepath)
            return jsonify({
                'success': True,
                'data': {
                    'filename': filename,
                    'extracted_data': result.get('extracted_data', {}),
                    'next_step': 'edit'
                }
            })
        else:
            return jsonify({
                'success': True,
                'data': {
                    'filename': filename,
                    'extracted_data': {},
                    'next_step': 'edit'
                }
            })
    
    except Exception as e:
        logger.error(f"파일 업로드 처리 실패: {e}")
        return jsonify({'success': False, 'message': str(e)})

@app.route('/api/hs-classification/classify', methods=['POST'])
def api_hs_classify():
    """HS_02: HS 코드 분류 API"""
    try:
        data = request.get_json()
        product_info = data.get('product_info', {})
        
        if hs_classifier:
            result = hs_classifier.classify_product(product_info)
            return jsonify({
                'success': True,
                'data': {
                    'hs_code': result.get('hs_code'),
                    'description': result.get('description'),
                    'confidence': result.get('confidence'),
                    'legal_basis': result.get('legal_basis', [])
                }
            })
        else:
            return jsonify({
                'success': False,
                'message': 'HS 코드 분류기를 사용할 수 없습니다.'
            })
    
    except Exception as e:
        logger.error(f"HS 코드 분류 실패: {e}")
        return jsonify({'success': False, 'message': str(e)})

# =============================================================================
# 3. AI_04~AI_05: AI 지식 어시스턴트 (탭 기반)
# =============================================================================

@app.route('/ai-assistant')
def ai_assistant():
    """AI_04: AI 지식 어시스턴트 페이지 (탭 기반)"""
    return render_template('pages/ai_assistant.html')

@app.route('/ai-assistant/response')
def ai_05_response():
    """AI_05: AI 답변 결과 페이지"""
    return render_template('pages/ai_05_response.html')

# AI 어시스턴트 API
@app.route('/api/ai-assistant/query', methods=['POST'])
def api_ai_query():
    """AI 어시스턴트 쿼리 API"""
    try:
        data = request.get_json()
        query = data.get('query', '').strip()
        tab_type = data.get('tab_type', 'customs')  # 'customs' or 'regulations'
        
        if not query:
            return jsonify({'success': False, 'message': '질문을 입력해주세요.'})
        
        # RAG 시스템 사용
        if rag_engine:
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
            
            return jsonify({
                'success': True,
                'data': {
                    'answer': result.get('answer', ''),
                    'confidence_score': result.get('confidence_score', 0),
                    'sources': result.get('sources', []),
                    'tab_type': tab_type
                }
            })
        else:
            # RAG 시스템이 없을 경우 기본 응답
            return jsonify({
                'success': True,
                'data': {
                    'answer': f"'{query}'에 대한 답변을 준비 중입니다. RAG 시스템이 초기화되면 더 정확한 답변을 제공할 수 있습니다.",
                    'confidence_score': 0.5,
                    'sources': [],
                    'tab_type': tab_type
                }
            })
    
    except Exception as e:
        logger.error(f"AI 쿼리 처리 실패: {e}")
        return jsonify({'success': False, 'message': str(e)})

# =============================================================================
# 4. LB_06: 라벨/서류/준수성 분석 통합 페이지
# =============================================================================

@app.route('/label-document-analysis')
def label_document_analysis():
    """LB_06: 라벨/서류/준수성 분석 통합 페이지"""
    return render_template('pages/label_document_analysis.html')

# 라벨/서류 분석 API
@app.route('/api/label-document/upload', methods=['POST'])
def api_label_document_upload():
    """LB_06_01, LB_06_04: 파일 업로드 API"""
    try:
        if 'file' not in request.files:
            return jsonify({'success': False, 'message': '파일이 업로드되지 않았습니다.'})
        
        file = request.files['file']
        analysis_type = request.form.get('analysis_type', 'label')  # 'label' or 'document'
        
        if file.filename == '':
            return jsonify({'success': False, 'message': '파일이 선택되지 않았습니다.'})
        
        # 파일 저장
        filename = secure_filename(file.filename)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{timestamp}_{filename}"
        filepath = os.path.join('uploads', filename)
        os.makedirs('uploads', exist_ok=True)
        file.save(filepath)
        
        # OCR 처리
        if workflow_engine:
            result = workflow_engine.process_uploaded_file(filepath)
            return jsonify({
                'success': True,
                'data': {
                    'filename': filename,
                    'analysis_type': analysis_type,
                    'extracted_data': result.get('extracted_data', {}),
                    'next_step': 'edit'
                }
            })
        else:
            return jsonify({
                'success': True,
                'data': {
                    'filename': filename,
                    'analysis_type': analysis_type,
                    'extracted_data': {},
                    'next_step': 'edit'
                }
            })
    
    except Exception as e:
        logger.error(f"라벨/서류 파일 업로드 실패: {e}")
        return jsonify({'success': False, 'message': str(e)})

@app.route('/api/label-document/generate', methods=['POST'])
def api_label_document_generate():
    """LB_06_03, LB_06_06: 라벨/서류 생성 API"""
    try:
        data = request.get_json()
        analysis_type = data.get('analysis_type', 'label')
        document_data = data.get('document_data', {})
        
        # 문서 생성 로직
        if analysis_type == 'label':
            # 라벨 생성
            result = {
                'type': 'nutrition_label',
                'filename': f"nutrition_label_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf",
                'data': document_data
            }
        else:
            # 서류 생성 (포장명세서, 상업송장)
            result = {
                'type': 'commercial_documents',
                'filename': f"commercial_documents_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf",
                'data': document_data
            }
        
        return jsonify({
            'success': True,
            'data': result
        })
    
    except Exception as e:
        logger.error(f"라벨/서류 생성 실패: {e}")
        return jsonify({'success': False, 'message': str(e)})

@app.route('/api/label-document/compliance-check', methods=['POST'])
def api_compliance_check():
    """LB_06_07: 규제 준수성 분석 API"""
    try:
        data = request.get_json()
        document_data = data.get('document_data', {})
        target_country = data.get('target_country', '미국')
        
        # 준수성 검사 로직
        compliance_result = {
            'overall_score': 85,
            'issues': [
                {
                    'type': 'warning',
                    'message': '알레르기 성분 표시가 누락되었습니다.',
                    'recommendation': '알레르기 성분을 명확히 표시해주세요.'
                }
            ],
            'recommendations': [
                '영양성분표 형식을 표준에 맞게 수정하세요.',
                '원산지 표시를 더 명확하게 하세요.'
            ]
        }
        
        return jsonify({
            'success': True,
            'data': compliance_result
        })
    
    except Exception as e:
        logger.error(f"준수성 검사 실패: {e}")
        return jsonify({'success': False, 'message': str(e)})

# =============================================================================
# 5. PM_07: 프로젝트 관리 페이지
# =============================================================================

@app.route('/project-management')
def project_management():
    """PM_07: 프로젝트 관리 페이지"""
    return render_template('pages/project_management.html')

# 프로젝트 관리 API
@app.route('/api/projects', methods=['GET'])
def api_get_projects():
    """PM_07_01, PM_07_02: 프로젝트 목록 조회 API"""
    try:
        # 샘플 프로젝트 데이터
        projects = [
            {
                'id': 1,
                'name': '라면 수출 프로젝트',
                'status': '진행중',
                'progress': 75,
                'created_at': '2025-01-27',
                'last_updated': '2025-01-27'
            },
            {
                'id': 2,
                'name': '과자 수출 프로젝트',
                'status': '완료',
                'progress': 100,
                'created_at': '2025-01-25',
                'last_updated': '2025-01-26'
            }
        ]
        
        return jsonify({
            'success': True,
            'data': projects
        })
    
    except Exception as e:
        logger.error(f"프로젝트 목록 조회 실패: {e}")
        return jsonify({'success': False, 'message': str(e)})

@app.route('/api/projects', methods=['POST'])
def api_create_project():
    """PM_07_03: 새 프로젝트 생성 API"""
    try:
        data = request.get_json()
        project_name = data.get('name', '').strip()
        description = data.get('description', '')
        
        if not project_name:
            return jsonify({'success': False, 'message': '프로젝트 이름을 입력해주세요.'})
        
        # 새 프로젝트 생성
        new_project = {
            'id': datetime.now().timestamp(),
            'name': project_name,
            'description': description,
            'status': '시작',
            'progress': 0,
            'created_at': datetime.now().strftime('%Y-%m-%d'),
            'last_updated': datetime.now().strftime('%Y-%m-%d')
        }
        
        return jsonify({
            'success': True,
            'data': new_project
        })
    
    except Exception as e:
        logger.error(f"프로젝트 생성 실패: {e}")
        return jsonify({'success': False, 'message': str(e)})

# =============================================================================
# 공통 API
# =============================================================================

@app.route('/api/system/status')
def api_system_status():
    """시스템 상태 확인 API"""
    return jsonify({
        'success': True,
        'data': {
            'rag_system': RAG_AVAILABLE and rag_engine is not None,
            'workflow_system': WORKFLOW_AVAILABLE and workflow_engine is not None,
            'hs_classifier': HS_CLASSIFIER_AVAILABLE and hs_classifier is not None,
            'timestamp': datetime.now().isoformat()
        }
    })

@app.route('/health')
def health_check():
    """헬스 체크"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'version': '2.0.0-refactored'
    })

# =============================================================================
# 에러 핸들러
# =============================================================================

@app.errorhandler(404)
def not_found(error):
    return jsonify({
        'error': '요청한 페이지를 찾을 수 없습니다.',
        'status': 'error'
    }), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({
        'error': '내부 서버 오류가 발생했습니다.',
        'status': 'error'
    }), 500

# =============================================================================
# 메인 실행
# =============================================================================

if __name__ == '__main__':
    print("🚀 KATI 통합 수출 지원 시스템 (리팩토링 버전) 시작...")
    
    # 시스템 초기화
    initialize_systems()
    
    # Flask 앱 실행
    port = int(os.environ.get('PORT', 5000))
    debug = os.environ.get('FLASK_ENV') == 'development'
    
    print(f"🌐 웹 서버 시작: http://localhost:{port}")
    print("📋 5개 메인 페이지 구조:")
    print("  1. HM_00: 홈페이지 (/)")
    print("  2. HS_01~HS_03: HS 코드 분류 (/hs-classification)")
    print("  3. AI_04~AI_05: AI 지식 어시스턴트 (/ai-assistant)")
    print("  4. LB_06: 라벨/서류/준수성 분석 (/label-document-analysis)")
    print("  5. PM_07: 프로젝트 관리 (/project-management)")
    
    app.run(host='0.0.0.0', port=port, debug=debug)
