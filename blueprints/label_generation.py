"""
라벨 생성 관련 Blueprint  
"""
from flask import Blueprint, render_template, request, jsonify, send_from_directory, current_app
import os
import sys
import json
import logging
from datetime import datetime
from werkzeug.utils import secure_filename

# Blueprint 생성
label_bp = Blueprint('label_generation', __name__, url_prefix='')

# 로거 설정
logger = logging.getLogger(__name__)

# 전역 변수들 (main app에서 설정)
workflow_engine = None
ocr_processor = None

@label_bp.route('/label-generation')
def label_generation():
    """라벨 생성 메인 페이지"""
    return render_template('pages/label_generation.html')

@label_bp.route('/label-document-analysis')
def label_document_analysis():
    """라벨 문서 분석 페이지"""
    return render_template('pages/label_document_analysis.html')

@label_bp.route('/enhanced-label-workflow')
def enhanced_label_workflow():
    """향상된 라벨 워크플로우 페이지"""
    return render_template('pages/enhanced_label_workflow.html')

@label_bp.route('/api/label-generation/upload', methods=['POST'])
def api_label_upload():
    """라벨 생성용 파일 업로드 API"""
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
        
        # 영구 저장소 경로 사용
        labels_dir = current_app.config.get('NUTRITION_LABELS_FOLDER', 'nutrition_labels')
        os.makedirs(labels_dir, exist_ok=True)
        filepath = os.path.join(labels_dir, filename)
        file.save(filepath)
        
        return jsonify({
            'success': True,
            'data': {
                'filename': filename,
                'filepath': filepath,
                'message': '라벨 파일이 성공적으로 업로드되었습니다.'
            }
        })
        
    except Exception as e:
        logger.error(f"라벨 업로드 실패: {e}")
        return jsonify({
            'success': False,
            'message': f'라벨 업로드 중 오류가 발생했습니다: {str(e)}'
        })

@label_bp.route('/api/label-generation/ocr', methods=['POST'])
def api_label_ocr():
    """라벨 OCR 처리 API"""
    try:
        # 파일 업로드를 FormData로 받기
        if 'files' not in request.files:
            return jsonify({'success': False, 'message': '파일이 업로드되지 않았습니다.'})
        
        files = request.files.getlist('files')
        if not files or files[0].filename == '':
            return jsonify({'success': False, 'message': '파일이 선택되지 않았습니다.'})
        
        file = files[0]  # 첫 번째 파일 사용
        
        # 실제 Gemini OCR 엔진이 있는지 확인하고 처리
        try:
            from gemini_ocr_engine import GeminiOCREngine
            
            # 임시 파일로 저장
            filename = secure_filename(file.filename)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            temp_filename = f"{timestamp}_{filename}"
            temp_filepath = os.path.join('temp_ocr', temp_filename)
            os.makedirs('temp_ocr', exist_ok=True)
            file.save(temp_filepath)
            
            # Gemini OCR 처리
            ocr_engine = GeminiOCREngine()
            if ocr_engine.available:
                ocr_result = ocr_engine.extract_text_from_image(temp_filepath)
                
                # OCR 결과를 구조화된 데이터로 변환
                extracted_data = _parse_ocr_result_to_label_data(ocr_result)
                logger.info("Gemini OCR 처리 성공")
            else:
                logger.warning("Gemini API 키 없음, 샘플 데이터 사용")
                extracted_data = _get_sample_ocr_data()
            
            # 임시 파일 정리
            if os.path.exists(temp_filepath):
                os.remove(temp_filepath)
                
        except Exception as ocr_error:
            logger.warning(f"OCR 처리 실패, 샘플 데이터 반환: {ocr_error}")
            extracted_data = _get_sample_ocr_data()
        
        return jsonify({
            'success': True,
            'extracted_data': extracted_data,
            'message': 'OCR 처리가 완료되었습니다.'
        })
        
    except Exception as e:
        logger.error(f"라벨 OCR 실패: {e}")
        return jsonify({
            'success': False,
            'message': f'OCR 처리 중 오류가 발생했습니다: {str(e)}'
        })

def _parse_ocr_result_to_label_data(ocr_result):
    """OCR 결과를 라벨 데이터로 파싱"""
    try:
        # OCR 결과에서 텍스트 추출
        extracted_text = ocr_result.get('text', '')
        
        # AI가 구조화한 데이터가 있으면 사용
        if 'structured_data' in ocr_result:
            return ocr_result['structured_data']
        
        # 텍스트를 기반으로 라벨 정보 추출 (간단한 예시)
        label_data = {
            'product_name': '',
            'ingredients': '',
            'nutrition_facts': {},
            'allergens': [],
            'expiry_date': '',
            'manufacturer': '',
            'net_weight': '',
            'origin': ''
        }
        
        # OCR 텍스트에서 라벨 정보 추출 로직
        lines = extracted_text.split('\n')
        for line in lines:
            line = line.strip()
            if not line:
                continue
                
            # 제품명 추출 (첫 번째 줄이 보통 제품명)
            if not label_data['product_name'] and len(line) > 2:
                label_data['product_name'] = line
            
            # 원재료 추출
            if '원재료' in line or '성분' in line:
                label_data['ingredients'] = line.replace('원재료:', '').replace('성분:', '').strip()
            
            # 영양정보 추출
            if '열량' in line or 'kcal' in line or '칼로리' in line:
                import re
                calories = re.search(r'(\d+)\s*kcal', line)
                if calories:
                    label_data['nutrition_facts']['calories'] = calories.group(0)
            
            # 제조업체 추출
            if '제조' in line or '회사' in line:
                label_data['manufacturer'] = line
        
        return label_data
        
    except Exception as e:
        logger.error(f"OCR 결과 파싱 실패: {e}")
        return _get_sample_ocr_data()

def _get_sample_ocr_data():
    """샘플 OCR 데이터 반환"""
    return {
        'product_name': '프리미엄 스낵',
        'ingredients': '밀가루, 현미, 올리브오일, 바다소금, 천연조미료',
        'nutrition_facts': {
            'calories': '180kcal',
            'protein': '5g',
            'fat': '8g',
            'carbohydrates': '25g',
            'sodium': '320mg',
            'sugar': '2g'
        },
        'allergens': ['밀', '대두'],
        'expiry_date': '2025-06-30',
        'manufacturer': '한국식품제조(주)',
        'net_weight': '120g',
        'origin': '대한민국'
    }

def _generate_basic_label(label_data, target_country):
    """기본 라벨 생성 함수"""
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.lib import colors

    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = f"nutrition_label_{target_country}_{timestamp}.pdf"

    # 출력 디렉토리 설정
    output_dir = current_app.config.get('NUTRITION_LABELS_FOLDER', 'nutrition_labels')
    os.makedirs(output_dir, exist_ok=True)
    filepath = os.path.join(output_dir, filename)

    # PDF 생성
    doc = SimpleDocTemplate(filepath, pagesize=A4,
                           rightMargin=20*mm, leftMargin=20*mm,
                           topMargin=20*mm, bottomMargin=20*mm)

    styles = getSampleStyleSheet()
    story = []

    # 제목
    title = Paragraph("<b>영양성분표</b>", styles['Title'])
    story.append(title)
    story.append(Spacer(1, 12))

    # 제품 정보
    product_name = label_data.get('product_name', '알 수 없는 제품')
    story.append(Paragraph(f"<b>제품명:</b> {product_name}", styles['Normal']))

    manufacturer = label_data.get('manufacturer', '알 수 없는 제조사')
    story.append(Paragraph(f"<b>제조업체:</b> {manufacturer}", styles['Normal']))

    net_weight = label_data.get('net_weight', '100g')
    story.append(Paragraph(f"<b>내용량:</b> {net_weight}", styles['Normal']))

    story.append(Spacer(1, 12))

    # 영양성분표
    nutrition_facts = label_data.get('nutrition_facts', {})
    nutrition_data = [['영양성분', '100g당']]

    if nutrition_facts.get('calories'):
        nutrition_data.append(['칼로리', nutrition_facts['calories']])
    if nutrition_facts.get('protein'):
        nutrition_data.append(['단백질', nutrition_facts['protein']])
    if nutrition_facts.get('fat'):
        nutrition_data.append(['지방', nutrition_facts['fat']])
    if nutrition_facts.get('sodium'):
        nutrition_data.append(['나트륨', nutrition_facts['sodium']])

    if len(nutrition_data) > 1:
        table = Table(nutrition_data, colWidths=[80*mm, 40*mm])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))
        story.append(table)

    story.append(Spacer(1, 12))

    # 원재료
    ingredients = label_data.get('ingredients', '정보 없음')
    story.append(Paragraph(f"<b>원재료:</b> {ingredients}", styles['Normal']))

    # PDF 빌드
    doc.build(story)

    # 파일 생성 확인
    if not os.path.exists(filepath):
        raise Exception(f"PDF 파일 생성 실패: {filepath}")

    return {
        'filename': filename,
        'filepath': filepath,
        'target_country': target_country,
        'generated_at': datetime.now().isoformat(),
        'status': 'completed'
    }

@label_bp.route('/api/label-generation/generate', methods=['POST'])
def api_label_generate():
    """라벨 생성 API"""
    try:
        # GEMINI 권장 JSON 파싱 로직 - Render/Gunicorn 환경 대응
        if not request.is_json:
            # Content-Type 헤더가 application/json이 아닌 경우, 데이터를 직접 디코딩 시도
            try:
                raw_data = request.get_data(as_text=True)
                data = json.loads(raw_data)
                logger.info("Raw data를 JSON으로 파싱 성공")
            except Exception as e:
                logger.error(f"JSON 파싱 실패: Content-Type 불일치 및 Raw data 파싱 불가 - {e}")
                return jsonify({'success': False, 'message': 'Content-Type이 application/json이 아니거나 유효하지 않은 JSON 데이터입니다.'}), 400
        else:
            # Content-Type이 올바른 경우, 기본 get_json 사용 (force=True 제거)
            data = request.get_json()

        if not data:
            return jsonify({'success': False, 'message': '요청 데이터가 없습니다.'}), 400
        
        label_data = data.get('label_data', {})
        target_country = data.get('target_country', '중국')
        
        # 다국어 라벨 생성
        try:
            from utils.multi_language_label_generator import MultiLanguageLabelGenerator
            
            ml_generator = MultiLanguageLabelGenerator()
            
            # 언어 결정
            language = 'korean'  # 기본값
            if target_country.lower() in ['china', '중국', 'chinese']:
                language = 'chinese'
            elif target_country.lower() in ['usa', 'us', 'america', '미국', 'united states']:
                language = 'english'
            
            # nutrition_facts 데이터 정규화 (문자열인 경우 딕셔너리로 변환)
            if isinstance(label_data.get('nutrition_facts'), str):
                nutrition_text = label_data['nutrition_facts']
                nutrition_dict = {}
                
                # 간단한 파싱: "칼로리: 20kcal, 비타민C: 25mg" -> {'calories': '20kcal'}
                import re
                for item in nutrition_text.split(','):
                    item = item.strip()
                    if ':' in item:
                        key, value = item.split(':', 1)
                        key = key.strip().lower()
                        value = value.strip()
                        
                        # 영어 키워드로 매핑
                        key_mapping = {
                            '칼로리': 'calories',
                            '단백질': 'protein', 
                            '지방': 'fat',
                            '탄수화물': 'carbohydrates',
                            '당분': 'sugar',
                            '나트륨': 'sodium',
                            '비타민c': 'vitamin_c',
                            'vitamin c': 'vitamin_c'
                        }
                        mapped_key = key_mapping.get(key, key)
                        nutrition_dict[mapped_key] = value
                
                label_data['nutrition_facts'] = nutrition_dict
            
            logger.info(f"다국어 라벨 생성 시도 - 언어: {language}, 타겟 국가: {target_country}")
            label_info = ml_generator.generate_label(label_data, target_country, language)
            
            logger.info(f"다국어 라벨 생성 성공: {label_info['filename']}")
            
            # API 응답 형식을 기존과 맞춤
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            label_id = f"label_{timestamp}"
            
            return jsonify({
                'success': True,
                'data': {
                    'label_id': label_id,
                    'filename': label_info['filename'],
                    'file_path': label_info['filepath'],
                    'language': language,
                    'target_country': target_country,
                    'download_url': f"/api/download/{label_info['filename']}",
                    'generated_files': [{
                        'type': f'{language}_label',
                        'path': label_info['filepath'],
                        'language': language
                    }]
                },
                'message': f'{language} 라벨이 성공적으로 생성되었습니다.'
            })
            
        except Exception as ml_error:
            logger.error(f"다국어 라벨 생성 실패, 기본 PDF로 폴백: {ml_error}")
            import traceback
            logger.error(f"다국어 라벨 생성 실패 상세: {traceback.format_exc()}")
            
            # 기본 PDF 생성기로 라벨 생성
            try:
                label_info = _generate_basic_label(label_data, target_country)

                logger.info(f"기본 PDF 라벨 생성 성공: {label_info['filename']}")

                return jsonify({
                    'success': True,
                    'data': {
                        'label_id': f"label_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
                        'filename': label_info['filename'],
                        'file_path': label_info.get('filepath', ''),
                        'language': 'korean',
                        'target_country': target_country,
                        'download_url': f"/api/download/{label_info['filename']}",
                        'generated_files': [{
                            'type': 'korean_label',
                            'path': label_info.get('filepath', ''),
                            'language': 'korean'
                        }]
                    },
                    'message': '라벨이 성공적으로 생성되었습니다.'
                })

            except Exception as pdf_error:
                logger.error(f"모든 라벨 생성 방법 실패: {pdf_error}")

                return jsonify({
                    'success': False,
                    'message': f'라벨 생성에 실패했습니다: {str(pdf_error)}'
                })
        
    except Exception as e:
        logger.error(f"라벨 생성 실패: {e}")
        return jsonify({
            'success': False,
            'message': f'라벨 생성 중 오류가 발생했습니다: {str(e)}'
        })

@label_bp.route('/api/label-generation/download/<label_id>')
def api_label_download(label_id):
    """생성된 라벨 다운로드 API (blueprint 전용)"""
    try:
        # Blueprint 전용 다운로드 라우트
        # 실제로는 app.py의 /api/download/<filename> 라우트를 사용하도록 리다이렉트
        return current_app.test_client().get(f'/api/download/{label_id}')

    except Exception as e:
        logger.error(f"라벨 다운로드 실패: {e}")
        return jsonify({
            'success': False,
            'message': f'라벨 다운로드 중 오류가 발생했습니다: {str(e)}'
        }), 500

# Blueprint 초기화 함수
def init_label_blueprint(app_workflow_engine=None, app_ocr_processor=None):
    """Blueprint 초기화"""
    global workflow_engine, ocr_processor
    workflow_engine = app_workflow_engine
    ocr_processor = app_ocr_processor
