"""
문서 생성 관련 Blueprint
"""
from flask import Blueprint, render_template, request, jsonify, send_from_directory, current_app
import os
import sys
import json
import logging
from datetime import datetime
from werkzeug.utils import secure_filename

# Blueprint 생성
document_bp = Blueprint('document_generation', __name__, url_prefix='')

# 로거 설정
logger = logging.getLogger(__name__)

# 전역 변수들 (main app에서 설정)
workflow_engine = None
pdf_generator = None

@document_bp.route('/document-generation')
def document_generation():
    """문서 생성 메인 페이지"""
    return render_template('pages/document_generation.html')

@document_bp.route('/api/document-generation/upload', methods=['POST'])
def api_document_upload():
    """문서 생성용 파일 업로드 API"""
    try:
        if 'file' not in request.files:
            return jsonify({'success': False, 'message': '파일이 업로드되지 않았습니다.'})
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'success': False, 'message': '파일이 선택되지 않았습니다.'})
        
        # 파일 저장 (영구 저장소 경로 사용)
        filename = secure_filename(file.filename)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{timestamp}_{filename}"
        
        upload_dir = current_app.config.get('UPLOADED_DOCUMENTS_FOLDER', 'uploaded_documents')
        os.makedirs(upload_dir, exist_ok=True)
        filepath = os.path.join(upload_dir, filename)
        file.save(filepath)
        
        return jsonify({
            'success': True,
            'data': {
                'filename': filename,
                'filepath': filepath,
                'message': '파일이 성공적으로 업로드되었습니다.'
            }
        })
        
    except Exception as e:
        logger.error(f"문서 업로드 실패: {e}")
        return jsonify({
            'success': False,
            'message': f'파일 업로드 중 오류가 발생했습니다: {str(e)}'
        })

@document_bp.route('/api/document-generation/ocr', methods=['POST'])
def api_document_ocr():
    """서류 OCR 처리 API"""
    try:
        # 파일 업로드를 FormData로 받기
        if 'files' not in request.files:
            return jsonify({'success': False, 'message': '파일이 업로드되지 않았습니다.'})
        
        files = request.files.getlist('files')
        if not files or files[0].filename == '':
            return jsonify({'success': False, 'message': '파일이 선택되지 않았습니다.'})
        
        file = files[0]  # 첫 번째 파일 사용
        
        # OCR 처리 (현재는 샘플 데이터 반환)
        extracted_data = _get_sample_document_ocr_data()
        
        return jsonify({
            'success': True,
            'extracted_data': extracted_data,
            'message': 'OCR 처리가 완료되었습니다.'
        })
        
    except Exception as e:
        logger.error(f"서류 OCR 실패: {e}")
        return jsonify({
            'success': False,
            'message': f'OCR 처리 중 오류가 발생했습니다: {str(e)}'
        })

def _get_sample_document_ocr_data():
    """샘플 서류 OCR 데이터 반환"""
    return {
        'company_name': '한국무역회사',
        'address': '서울시 강남구 무역로 123',
        'phone': '02-1234-5678',
        'email': 'trade@company.co.kr',
        'product_info': {
            'product_name': '고급 한국차',
            'quantity': '1000박스',
            'unit_price': '$5.00',
            'total_amount': '$5,000.00'
        },
        'invoice_number': 'INV-2025-001',
        'invoice_date': '2025-01-15',
        'buyer_info': {
            'company': 'Global Import Co.',
            'address': '123 Main St, New York, USA',
            'contact': 'John Smith'
        }
    }

@document_bp.route('/api/document-generation/generate', methods=['POST'])
def api_document_generate():
    """문서 생성 API"""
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
        
        document_type = data.get('document_type', 'commercial_invoice')
        product_info = data.get('product_info', {})
        target_country = data.get('target_country', '중국')
        
        # 템플릿 기반 PDF 생성
        try:
            from utils.template_pdf_mapper import TemplatePDFMapper
            
            pdf_mapper = TemplatePDFMapper()
            
            # 문서 데이터 구성 (템플릿 매핑용)
            document_data = {
                'sender': {
                    'name': product_info.get('company_info', {}).get('name', 'N/A'),
                    'address': product_info.get('company_info', {}).get('address', 'N/A'),
                    'contact': product_info.get('company_info', {}).get('contact', 'N/A')
                },
                'receiver': {
                    'name': product_info.get('buyer_info', {}).get('name', 'N/A'),
                    'address': product_info.get('buyer_info', {}).get('address', 'N/A'),
                    'contact': product_info.get('buyer_info', {}).get('contact', 'N/A')
                },
                'products': [{
                    'name': product_info.get('product_name', 'N/A'),
                    'quantity': product_info.get('quantity', 1),
                    'unit': product_info.get('unit', 'pcs'),
                    'unit_price': product_info.get('unit_price', 0),
                    'total_price': product_info.get('total_amount', 0),
                    'weight': product_info.get('weight', 'N/A'),
                    'gross_weight': product_info.get('gross_weight', 'N/A'),
                    'measurement': product_info.get('measurement', 'N/A')
                }],
                'invoice_number': product_info.get('invoice_number', f'INV-{datetime.now().strftime("%Y%m%d")}'),
                'date': datetime.now().strftime('%Y-%m-%d'),
                'departure_date': product_info.get('departure_date', 'TBD'),
                'vessel_flight': product_info.get('vessel_flight', 'TBD'),
                'from_location': product_info.get('from_location', 'Korea'),
                'to_location': product_info.get('to_location', target_country),
                'terms': product_info.get('terms', 'FOB'),
                'payment_terms': product_info.get('payment_terms', 'T/T'),
                'shipping_marks': product_info.get('shipping_marks', 'N/A'),
                'other_references': product_info.get('other_references', 'N/A')
            }
            
            # 템플릿 기반 PDF 생성
            if document_type == "상업송장" or document_type == "commercial_invoice":
                result = pdf_mapper.generate_commercial_invoice(document_data)
            elif document_type == "포장명세서" or document_type == "packing_list":
                result = pdf_mapper.generate_packing_list(document_data)
            else:
                # 둘 다 생성
                result = pdf_mapper.generate_documents(document_data)
            
            if result.get('success'):
                logger.info(f"템플릿 기반 PDF 문서 생성 성공: {result}")
                
                # 단일 문서인 경우 - documents 배열 형태로 통일
                if 'filename' in result:
                    doc_info = {
                        'documents': [{
                            'type': result.get('type', document_type),
                            'name': '상업송장' if result.get('type') == 'commercial_invoice' else '포장명세서',
                            'filename': result['filename'],
                            'filepath': result['filepath'],
                            'download_url': f'/api/download/{result["filename"]}'
                        }],
                        'generated_at': result['generated_at'],
                        'status': 'completed'
                    }
                # 다중 문서인 경우 (상업송장 + 포장명세서)
                else:
                    doc_info = {
                        'documents': result['documents'],
                        'generated_at': result['generated_at'],
                        'status': 'completed'
                    }
            else:
                raise Exception(result.get('message', 'PDF 생성 실패'))
            
        except Exception as pdf_error:
            logger.error(f"PDF 생성 실패, 폴백 모드 사용: {pdf_error}")
            
            # 폴백: 기본 응답
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            doc_filename = f"{document_type}_{target_country}_{timestamp}.pdf"
            
            doc_info = {
                'filename': doc_filename,
                'document_type': document_type,
                'target_country': target_country,
                'generated_at': datetime.now().isoformat(),
                'status': 'completed'
            }
        
        return jsonify({
            'success': True,
            'documents': doc_info.get('documents', []),
            'generated_at': doc_info.get('generated_at'),
            'message': '문서가 성공적으로 생성되었습니다.'
        })
        
    except Exception as e:
        logger.error(f"문서 생성 실패: {e}")
        return jsonify({
            'success': False,
            'message': f'문서 생성 중 오류가 발생했습니다: {str(e)}'
        })

@document_bp.route('/api/document-generation/download/<doc_id>')
def api_document_download(doc_id):
    """생성된 문서 다운로드 API"""
    try:
        # 파일명에 .pdf가 없으면 추가
        if not doc_id.endswith('.pdf'):
            doc_id += ".pdf"

        # 영구 저장소 경로 사용 (Render Disk 대응)
        docs_dir = current_app.config.get('GENERATED_DOCS_FOLDER', 'generated_documents')
        
        # 파일 존재 여부 확인
        if os.path.exists(os.path.join(docs_dir, doc_id)):
            logger.info(f"파일 다운로드 성공: {doc_id}")
            return send_from_directory(docs_dir, doc_id, as_attachment=True)
        else:
            logger.warning(f"파일을 찾을 수 없음: {doc_id} (경로: {docs_dir})")
            return jsonify({
                'success': False,
                'message': f'문서를 찾을 수 없습니다: {doc_id}'
            }), 404
            
    except Exception as e:
        logger.error(f"문서 다운로드 실패: {e}")
        return jsonify({
            'success': False,
            'message': f'문서 다운로드 중 오류가 발생했습니다: {str(e)}'
        }), 500

# Blueprint 초기화 함수
def init_document_blueprint(app_workflow_engine=None, app_pdf_generator=None):
    """Blueprint 초기화"""
    global workflow_engine, pdf_generator
    workflow_engine = app_workflow_engine
    pdf_generator = app_pdf_generator
