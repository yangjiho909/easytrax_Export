"""
HS 코드 분류 관련 Blueprint
"""
from flask import Blueprint, render_template, request, jsonify, session
from werkzeug.utils import secure_filename
import os
import sys
import json
from datetime import datetime
import logging
import hashlib

# 상위 디렉토리에서 모듈 import
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils import allowed_file, save_uploaded_file, generate_timestamp

# Blueprint 생성
hs_bp = Blueprint('hs_classification', __name__, url_prefix='')

# 로거 설정
logger = logging.getLogger(__name__)

# 전역 변수들 (app.py에서 가져와야 할 변수들)
# 이 변수들은 main app에서 Blueprint 등록 시 설정됩니다
workflow_engine = None
gemini_ocr = None
hs_classifier = None
PERFORMANCE_MONITORING_ENABLED = False
GEMINI_OCR_AVAILABLE = False
WORKFLOW_AVAILABLE = False
CACHING_ENABLED = False

def track_api(route, method):
    """API 추적 데코레이터 (성능 모니터링용)"""
    def decorator(func):
        if PERFORMANCE_MONITORING_ENABLED:
            # 실제 성능 모니터링 로직
            return func
        return func
    return decorator

def get_cached_ocr_result(file_hash):
    """캐시된 OCR 결과 조회"""
    # 캐시 로직 구현 필요
    return None

def cache_ocr_result(file_hash, result):
    """OCR 결과 캐싱"""
    # 캐시 로직 구현 필요
    pass

# 라우트 정의
@hs_bp.route('/hs-classification')
def hs_classification_home():
    """HS 코드 분류 메인 페이지"""
    return render_template('pages/hs_classification.html')

@hs_bp.route('/hs-classification/upload')
def hs_01_upload():
    """HS_01: HS코드 분류 시작 페이지 - 파일 업로드"""
    return render_template('pages/hs_01_upload.html')

@hs_bp.route('/hs-classification/edit')
def hs_02_edit():
    """HS_02: HS코드 정보 수정 페이지"""
    return render_template('pages/hs_02_edit.html')

@hs_bp.route('/hs-classification/result')
def hs_03_result():
    """HS_03: HS코드 결과 페이지"""
    return render_template('pages/hs_03_result.html')

# API 라우트들
@hs_bp.route('/api/hs-code/extract-info', methods=['POST'])
def api_hs_code_extract_info():
    """HS 코드 정보 추출 API - 파일 수신 테스트용"""
    try:
        if 'file' not in request.files:
            return jsonify({
                'success': False,
                'error': '파일이 제공되지 않았습니다.'
            }), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({
                'success': False,
                'error': '파일이 선택되지 않았습니다.'
            }), 400
        
        # 파일 수신 성공 응답
        return jsonify({
            'success': True,
            'message': '파일 수신 성공',
            'filename': file.filename,
            'file_size': len(file.read()),
            'content_type': file.content_type
        })
        
    except Exception as e:
        logger.error(f"HS 코드 정보 추출 API 오류: {e}")
        return jsonify({
            'success': False,
            'error': f'서버 오류: {str(e)}'
        }), 500

@hs_bp.route('/api/hs-classification/upload', methods=['POST'])
def api_hs_upload():
    """HS_01: 파일 업로드 API - OCR 실패시에도 2번 정보수정 탭으로 진행 가능"""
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
        
        # OCR 처리 시도 (캐싱 적용)
        extracted_data = {}
        ocr_success = False
        ocr_message = ""
        
        # 파일 해시 생성 (캐싱용)
        file_hash = None
        if CACHING_ENABLED:
            file.seek(0)
            file_content = file.read()
            file_hash = hashlib.md5(file_content).hexdigest()
            file.seek(0)  # 포인터 리셋
            
            # 캐시된 OCR 결과 확인
            cached_ocr = get_cached_ocr_result(file_hash)
            if cached_ocr:
                extracted_data = cached_ocr
                ocr_success = True
                ocr_message = "캐시된 OCR 결과를 사용했습니다."
                logger.info(f"캐시된 OCR 결과 사용: {filename}")
                
                return jsonify({
                    'success': True,
                    'filename': filename,
                    'extracted_data': extracted_data,
                    'ocr_message': ocr_message,
                    'cached': True
                })
        
        # 1순위: Gemini OCR 엔진 시도
        if gemini_ocr and GEMINI_OCR_AVAILABLE:
            try:
                logger.info(f"Gemini OCR 처리 시작: {filename}")
                ocr_result = gemini_ocr.extract_text_from_image(filepath)
                # Gemini OCR 결과를 워크플로우 엔진 형식으로 변환
                extracted_data = {}
                if isinstance(ocr_result, dict):
                    for key, value_dict in ocr_result.items():
                        if isinstance(value_dict, dict) and 'value' in value_dict:
                            extracted_data[key] = value_dict['value']
                        else:
                            extracted_data[key] = value_dict
                
                ocr_success = True
                ocr_message = "Gemini OCR 처리가 완료되었습니다."
                logger.info(f"Gemini OCR 처리 성공: {filename}")
                
                # OCR 결과 캐싱
                if CACHING_ENABLED and file_hash:
                    cache_ocr_result(file_hash, extracted_data)
            except Exception as ocr_error:
                ocr_success = False
                ocr_message = f"Gemini OCR 처리 실패: {str(ocr_error)}"
                logger.warning(f"Gemini OCR 처리 실패, 백업 엔진 시도: {filename} - {ocr_error}")
        else:
            logger.info("Gemini OCR 엔진을 사용할 수 없음")
        
        # 2순위: 워크플로우 엔진으로 백업 처리
        if not ocr_success and workflow_engine and WORKFLOW_AVAILABLE:
            try:
                logger.info(f"워크플로우 엔진 OCR 처리 시작: {filename}")
                result = workflow_engine.process_uploaded_file(filepath)
                extracted_data = result.get('extracted_data', {}) if isinstance(result, dict) else {}
                ocr_success = True
                ocr_message = "워크플로우 엔진 OCR 처리가 완료되었습니다."
                logger.info(f"워크플로우 엔진 OCR 처리 성공: {filename}")
            except Exception as ocr_error:
                ocr_success = False
                ocr_message = f"OCR 처리 중 오류가 발생했습니다: {str(ocr_error)}"
                logger.warning(f"OCR 처리 실패: {filename} - {ocr_error}")
        else:
            if not ocr_success:
                logger.info("워크플로우 엔진을 사용할 수 없음")
        
        if not ocr_success:
            ocr_message = "OCR 엔진을 사용할 수 없습니다. 수동으로 정보를 입력해주세요."
            logger.warning("모든 OCR 엔진이 실패하거나 초기화되지 않음")
        
        # OCR 성공/실패와 관계없이 항상 2번 정보수정 탭으로 진행
        return jsonify({
            'success': True,
            'data': {
                'filename': filename,
                'extracted_data': extracted_data,
                'ocr_success': ocr_success,
                'ocr_message': ocr_message,
                'next_step': 'edit',  # 항상 2번 정보수정 탭으로 진행
                'can_proceed': True   # OCR 실패해도 진행 가능
            }
        })
    
    except Exception as e:
        logger.error(f"파일 업로드 처리 실패: {e}")
        import traceback
        logger.error(traceback.format_exc())
        # 파일 업로드 자체가 실패한 경우에도 fallback으로 진행 가능하도록
        return jsonify({
            'success': False,
            'message': f"파일 업로드 중 오류가 발생했습니다: {str(e)}",
            'data': {
                'filename': 'manual_input',
                'extracted_data': {},
                'ocr_success': False,
                'ocr_message': f"파일 업로드 중 오류 발생: {str(e)}",
                'next_step': 'edit',
                'can_proceed': True,
                'fallback_mode': True
            }
        })

@hs_bp.route('/api/hs-classification/skip-upload', methods=['POST'])
def api_hs_skip_upload():
    """HS_01: 파일 업로드 건너뛰기 API - "파일 없이 진행" 버튼"""
    try:
        logger.info("사용자가 파일 업로드를 건너뛰고 2번 정보수정 탭으로 진행")
        
        return jsonify({
            'success': True,
            'data': {
                'filename': 'manual_input',
                'extracted_data': {},
                'ocr_success': False,
                'ocr_message': "파일 업로드를 건너뛰고 수동 입력으로 진행합니다.",
                'next_step': 'edit',
                'can_proceed': True,
                'manual_mode': True
            }
        })
        
    except Exception as e:
        logger.error(f"파일 업로드 건너뛰기 처리 실패: {e}")
        return jsonify({
            'success': False,
            'message': f"처리 중 오류가 발생했습니다: {str(e)}"
        })

@hs_bp.route('/api/hs-classification/classify', methods=['POST'])
def api_hs_classify():
    """HS_02: HS 분류 API - 실제 분류 수행"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': '요청 데이터가 없습니다.'})
        
        # 제품 정보 추출
        product_name = data.get('product_name', '').strip()
        product_description = data.get('product_description', '').strip()
        
        if not product_name and not product_description:
            return jsonify({
                'success': False,
                'message': '제품명 또는 제품 설명을 입력해주세요.'
            })
        
        # HS 분류기 사용 (가능한 경우)
        classification_result = {}
        
        if hs_classifier:
            try:
                # HS 분류 수행
                result = hs_classifier.classify_product(
                    product_name=product_name,
                    product_description=product_description
                )
                classification_result = result
                logger.info(f"HS 분류 성공: {product_name}")
            except Exception as classify_error:
                logger.warning(f"HS 분류 실패: {classify_error}")
                # 분류 실패 시 기본 응답
                classification_result = {
                    'predicted_hs_code': '0000.00.00',
                    'confidence': 0.0,
                    'description': '분류 엔진 오류로 기본값을 반환합니다.',
                    'category': '기타',
                    'suggestions': []
                }
        else:
            # 분류기가 없을 때 기본 응답
            classification_result = {
                'predicted_hs_code': '0000.00.00',
                'confidence': 0.0,
                'description': 'HS 분류 엔진이 초기화되지 않았습니다.',
                'category': '기타',
                'suggestions': []
            }
        
        return jsonify({
            'success': True,
            'data': {
                'product_name': product_name,
                'product_description': product_description,
                'classification_result': classification_result,
                'timestamp': datetime.now().isoformat()
            }
        })
        
    except Exception as e:
        logger.error(f"HS 분류 처리 실패: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({
            'success': False,
            'message': f'HS 분류 중 오류가 발생했습니다: {str(e)}'
        })

# Blueprint 초기화 함수 (main app에서 호출)
def init_hs_blueprint(app_workflow_engine=None, app_gemini_ocr=None, app_hs_classifier=None, 
                      performance_monitoring=False, gemini_available=False, 
                      workflow_available=False, caching_enabled=False):
    """Blueprint 초기화 - main app에서 호출하여 전역 변수들을 설정"""
    global workflow_engine, gemini_ocr, hs_classifier
    global PERFORMANCE_MONITORING_ENABLED, GEMINI_OCR_AVAILABLE, WORKFLOW_AVAILABLE, CACHING_ENABLED
    
    workflow_engine = app_workflow_engine
    gemini_ocr = app_gemini_ocr
    hs_classifier = app_hs_classifier
    PERFORMANCE_MONITORING_ENABLED = performance_monitoring
    GEMINI_OCR_AVAILABLE = gemini_available
    WORKFLOW_AVAILABLE = workflow_available
    CACHING_ENABLED = caching_enabled
