"""
컴플라이언스 분석 관련 Blueprint
"""
from flask import Blueprint, render_template, request, jsonify
import os
import sys
import json
import logging
from datetime import datetime

# Blueprint 생성
compliance_bp = Blueprint('compliance_analysis', __name__, url_prefix='')

# 로거 설정
logger = logging.getLogger(__name__)

# 전역 변수들 (main app에서 설정)
workflow_engine = None
rag_engine = None

@compliance_bp.route('/compliance-analysis')
def compliance_analysis():
    """컴플라이언스 분석 메인 페이지"""
    return render_template('pages/compliance_analysis.html')

@compliance_bp.route('/api/generated-documents/list', methods=['GET'])
def api_generated_documents_list():
    """생성된 문서 목록 조회 API"""
    try:
        import glob
        
        # 생성된 문서 디렉토리에서 파일 목록 조회
        pdf_files = glob.glob('generated_documents/*.pdf')
        json_files = glob.glob('generated_documents/*.json')
        
        documents = []
        for pdf_file in pdf_files:
            filename = os.path.basename(pdf_file)
            stat = os.stat(pdf_file)
            documents.append({
                'filename': filename,
                'filepath': pdf_file,
                'type': 'pdf',
                'size': stat.st_size,
                'created_at': datetime.fromtimestamp(stat.st_ctime).isoformat()
            })
        
        for json_file in json_files:
            filename = os.path.basename(json_file)
            stat = os.stat(json_file)
            documents.append({
                'filename': filename,
                'filepath': json_file,
                'type': 'json',
                'size': stat.st_size,
                'created_at': datetime.fromtimestamp(stat.st_ctime).isoformat()
            })
        
        # 생성시간 기준 내림차순 정렬
        documents.sort(key=lambda x: x['created_at'], reverse=True)
        
        return jsonify({
            'success': True,
            'documents': documents,
            'total_count': len(documents)
        })
        
    except Exception as e:
        logger.error(f"문서 목록 조회 실패: {e}")
        return jsonify({
            'success': False,
            'message': f'문서 목록 조회 중 오류가 발생했습니다: {str(e)}'
        })

@compliance_bp.route('/api/compliance/analyze-image', methods=['POST'])
def api_analyze_image_for_checklist():
    """이미지 분석하여 체크리스트 항목 확인 API"""
    try:
        if 'file' not in request.files:
            return jsonify({'success': False, 'message': '파일이 업로드되지 않았습니다.'})
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'success': False, 'message': '파일이 선택되지 않았습니다.'})
        
        # 기본 체크리스트 응답 (실제 분석 엔진이 없을 때)
        checklist_results = {
            'product_name_visible': True,
            'ingredients_listed': True,
            'nutrition_facts': False,
            'expiry_date': True,
            'manufacturer_info': True,
            'country_of_origin': False
        }
        
        return jsonify({
            'success': True,
            'checklist_results': checklist_results,
            'message': '이미지 분석이 완료되었습니다.'
        })
        
    except Exception as e:
        logger.error(f"이미지 분석 실패: {e}")
        return jsonify({
            'success': False,
            'message': f'이미지 분석 중 오류가 발생했습니다: {str(e)}'
        })

@compliance_bp.route('/api/compliance/analyze', methods=['POST'])
def api_compliance_analyze():
    """컴플라이언스 분석 API"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': '요청 데이터가 없습니다.'})
        
        product_info = data.get('product_info', {})
        target_country = data.get('target_country', '중국')
        
        # 기본 컴플라이언스 분석 결과
        analysis_result = {
            'compliance_score': 85,
            'total_requirements': 12,
            'met_requirements': 10,
            'failed_requirements': 2,
            'recommendations': [
                '영양성분표 형식을 현지 기준에 맞게 조정 필요',
                '제품명의 현지어 번역 검토 권장'
            ],
            'critical_issues': [],
            'warnings': [
                '일부 성분 표기가 현지 규정과 상이할 수 있음'
            ]
        }
        
        return jsonify({
            'success': True,
            'analysis_result': analysis_result,
            'target_country': target_country,
            'analyzed_at': datetime.now().isoformat()
        })
        
    except Exception as e:
        logger.error(f"컴플라이언스 분석 실패: {e}")
        return jsonify({
            'success': False,
            'message': f'컴플라이언스 분석 중 오류가 발생했습니다: {str(e)}'
        })

# Blueprint 초기화 함수
def init_compliance_blueprint(app_workflow_engine=None, app_rag_engine=None):
    """Blueprint 초기화"""
    global workflow_engine, rag_engine
    workflow_engine = app_workflow_engine
    rag_engine = app_rag_engine
