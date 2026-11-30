#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
PDF 템플릿 매핑 시스템
기존 PDF 템플릿에 좌표 정보를 사용해서 데이터를 매핑합니다.
"""

import os
import json
from datetime import datetime
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter, A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import black
import tempfile
import logging

try:
    from PyPDF2 import PdfReader, PdfWriter
    PYPDF2_AVAILABLE = True
except ImportError:
    try:
        from pypdf import PdfReader, PdfWriter
        PYPDF2_AVAILABLE = True
    except ImportError:
        PYPDF2_AVAILABLE = False
        print("⚠️ PyPDF2 또는 pypdf 모듈이 없습니다. PDF 템플릿 매핑 기능이 제한됩니다.")

logger = logging.getLogger(__name__)

class TemplatePDFMapper:
    """PDF 템플릿에 데이터를 매핑하는 클래스"""
    
    def __init__(self, templates_dir=None):
        self.templates_dir = templates_dir or os.path.join(os.getcwd(), '02_label_document', 'uploaded_templates')
        self.output_dir = 'generated_pdfs'
        os.makedirs(self.output_dir, exist_ok=True)
        
        # 한글 폰트 설정
        self._setup_korean_font()
    
    def _setup_korean_font(self):
        """한글 폰트 설정"""
        korean_fonts = [
            'C:/Windows/Fonts/malgun.ttf',     # 맑은 고딕
            'C:/Windows/Fonts/gulim.ttc',      # 굴림
            'C:/Windows/Fonts/batang.ttc',     # 바탕
            'C:/Windows/Fonts/msyh.ttc',       # Microsoft YaHei
        ]
        
        self.korean_font = None
        for font_path in korean_fonts:
            if os.path.exists(font_path):
                try:
                    pdfmetrics.registerFont(TTFont('KoreanFont', font_path))
                    self.korean_font = 'KoreanFont'
                    logger.info(f"한글 폰트 등록 성공: {font_path}")
                    break
                except Exception as e:
                    logger.warning(f"한글 폰트 등록 실패 {font_path}: {e}")
        
        if not self.korean_font:
            self.korean_font = 'Helvetica'
            logger.warning("한글 폰트를 찾을 수 없어 기본 폰트를 사용합니다.")
    
    def _load_mapping_coordinates(self, mapping_file):
        """좌표 매핑 파일을 로드"""
        mapping_path = os.path.join(self.templates_dir, mapping_file)
        try:
            with open(mapping_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"좌표 매핑 파일 로드 실패 {mapping_path}: {e}")
            return {}
    
    def generate_commercial_invoice(self, data):
        """상업송장 생성"""
        if not PYPDF2_AVAILABLE:
            return {'success': False, 'message': 'PDF 처리 모듈이 없습니다.'}
        
        try:
            # 템플릿과 좌표 매핑 로드
            template_path = os.path.join(self.templates_dir, '상업송장 빈 템플릿.pdf')
            coordinates = self._load_mapping_coordinates('상업송장 좌표 반영.json')
            
            if not os.path.exists(template_path):
                return {'success': False, 'message': '상업송장 템플릿을 찾을 수 없습니다.'}
            
            # 출력 파일 경로
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            output_filename = f'commercial_invoice_{timestamp}.pdf'
            output_path = os.path.join(self.output_dir, output_filename)
            
            # 데이터 매핑
            field_data = self._prepare_commercial_invoice_data(data)
            
            # PDF 생성
            result = self._overlay_text_on_template(template_path, output_path, field_data, coordinates)
            
            if result:
                return {
                    'success': True,
                    'filename': output_filename,
                    'filepath': output_path,
                    'type': 'commercial_invoice',
                    'generated_at': datetime.now().isoformat()
                }
            else:
                return {'success': False, 'message': 'PDF 생성 실패'}
                
        except Exception as e:
            logger.error(f"상업송장 생성 오류: {e}")
            return {'success': False, 'message': f'생성 오류: {str(e)}'}
    
    def generate_packing_list(self, data):
        """포장명세서 생성"""
        if not PYPDF2_AVAILABLE:
            return {'success': False, 'message': 'PDF 처리 모듈이 없습니다.'}
        
        try:
            # 템플릿과 좌표 매핑 로드
            template_path = os.path.join(self.templates_dir, '포장명세서 빈 템플릿.pdf')
            coordinates = self._load_mapping_coordinates('포장명세서 좌표 반영.json')
            
            if not os.path.exists(template_path):
                return {'success': False, 'message': '포장명세서 템플릿을 찾을 수 없습니다.'}
            
            # 출력 파일 경로
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            output_filename = f'packing_list_{timestamp}.pdf'
            output_path = os.path.join(self.output_dir, output_filename)
            
            # 데이터 매핑
            field_data = self._prepare_packing_list_data(data)
            
            # PDF 생성
            result = self._overlay_text_on_template(template_path, output_path, field_data, coordinates)
            
            if result:
                return {
                    'success': True,
                    'filename': output_filename,
                    'filepath': output_path,
                    'type': 'packing_list',
                    'generated_at': datetime.now().isoformat()
                }
            else:
                return {'success': False, 'message': 'PDF 생성 실패'}
                
        except Exception as e:
            logger.error(f"포장명세서 생성 오류: {e}")
            return {'success': False, 'message': f'생성 오류: {str(e)}'}
    
    def _prepare_commercial_invoice_data(self, data):
        """상업송장 데이터 준비"""
        # 기본값 설정
        sender = data.get('sender', {})
        receiver = data.get('receiver', {})
        products = data.get('products', [{}])
        first_product = products[0] if products else {}
        
        return {
            'shipper_seller': f"{sender.get('name', 'N/A')}\n{sender.get('address', '')}\n{sender.get('contact', '')}",
            'invoice_no_date': f"Invoice No: {data.get('invoice_number', 'N/A')}\nDate: {data.get('date', 'N/A')}",
            'lc_no_date': f"L/C No: {data.get('lc_number', 'N/A')}\nDate: {data.get('lc_date', 'N/A')}",
            'buyer': f"{receiver.get('name', 'N/A')}\n{receiver.get('address', '')}\n{receiver.get('contact', '')}",
            'other_references': data.get('other_references', 'N/A'),
            'departure_date': data.get('departure_date', 'N/A'),
            'vessel_flight': data.get('vessel_flight', 'N/A'),
            'from_location': data.get('from_location', 'Korea'),
            'to_location': data.get('to_location', 'N/A'),
            'terms_delivery_payment': f"Terms: {data.get('terms', 'FOB')}\nPayment: {data.get('payment_terms', 'T/T')}",
            'shipping_marks': data.get('shipping_marks', 'N/A'),
            'package_count_type': f"{first_product.get('quantity', 0)} {first_product.get('unit', 'pcs')}",
            'goods_description': first_product.get('name', 'N/A'),
            'quantity': str(first_product.get('quantity', 0)),
            'unit_price': f"${first_product.get('unit_price', 0):.2f}",
            'amount': f"${first_product.get('total_price', 0):.2f}",
            'signed_by': data.get('signed_by', sender.get('name', 'Authorized Signature'))
        }
    
    def _prepare_packing_list_data(self, data):
        """포장명세서 데이터 준비"""
        # 기본값 설정
        sender = data.get('sender', {})
        receiver = data.get('receiver', {})
        products = data.get('products', [{}])
        first_product = products[0] if products else {}
        
        return {
            'seller': f"{sender.get('name', 'N/A')}\n{sender.get('address', '')}\n{sender.get('contact', '')}",
            'consignee': f"{receiver.get('name', 'N/A')}\n{receiver.get('address', '')}\n{receiver.get('contact', '')}",
            'notify_party': receiver.get('name', 'N/A'),
            'departure_date': data.get('departure_date', 'N/A'),
            'vessel_flight': data.get('vessel_flight', 'N/A'),
            'from_location': data.get('from_location', 'Korea'),
            'to_location': data.get('to_location', 'N/A'),
            'invoice_no_date': f"Invoice No: {data.get('invoice_number', 'N/A')}\nDate: {data.get('date', 'N/A')}",
            'buyer': receiver.get('name', 'N/A'),
            'other_references': data.get('other_references', 'N/A'),
            'shipping_marks': data.get('shipping_marks', 'N/A'),
            'package_count_type': f"{first_product.get('quantity', 0)} {first_product.get('unit', 'pcs')}",
            'goods_description': first_product.get('name', 'N/A'),
            'quantity_net_weight': f"Qty: {first_product.get('quantity', 0)}\nNet: {first_product.get('weight', 'N/A')}",
            'gross_weight': first_product.get('gross_weight', 'N/A'),
            'measurement': first_product.get('measurement', 'N/A'),
            'signed_by': data.get('signed_by', sender.get('name', 'Authorized Signature'))
        }
    
    def _overlay_text_on_template(self, template_path, output_path, field_data, coordinates):
        """템플릿 PDF에 텍스트 오버레이"""
        try:
            # 기존 PDF 읽기
            with open(template_path, 'rb') as template_file:
                reader = PdfReader(template_file)
                writer = PdfWriter()
                
                # 첫 번째 페이지 가져오기
                page = reader.pages[0]
                
                # 임시 오버레이 PDF 생성
                with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as temp_file:
                    temp_path = temp_file.name
                
                # 오버레이 PDF 생성
                c = canvas.Canvas(temp_path, pagesize=A4)
                
                # 텍스트 추가
                for field_name, text_value in field_data.items():
                    if field_name in coordinates:
                        coord = coordinates[field_name]
                        x = coord['x']
                        y = A4[1] - coord['y']  # Y축 반전 (ReportLab은 아래에서 위로)
                        font_size = coord.get('font_size', 9)
                        
                        c.setFont(self.korean_font, font_size)
                        c.setFillColor(black)
                        
                        # 여러 줄 텍스트 처리
                        if '\n' in str(text_value):
                            lines = str(text_value).split('\n')
                            for i, line in enumerate(lines):
                                c.drawString(x, y - (i * font_size * 1.2), line)
                        else:
                            c.drawString(x, y, str(text_value))
                
                c.save()
                
                # 오버레이 PDF 읽기
                with open(temp_path, 'rb') as overlay_file:
                    overlay_reader = PdfReader(overlay_file)
                    overlay_page = overlay_reader.pages[0]
                    
                    # 페이지 병합
                    page.merge_page(overlay_page)
                    writer.add_page(page)
                
                # 나머지 페이지들 추가 (여러 페이지인 경우)
                for page_num in range(1, len(reader.pages)):
                    writer.add_page(reader.pages[page_num])
                
                # 최종 PDF 저장
                with open(output_path, 'wb') as output_file:
                    writer.write(output_file)
                
                # 임시 파일 삭제
                os.unlink(temp_path)
                
                logger.info(f"PDF 템플릿 매핑 완료: {output_path}")
                return True
                
        except Exception as e:
            logger.error(f"PDF 오버레이 생성 실패: {e}")
            return False
    
    def generate_documents(self, data):
        """상업송장과 포장명세서를 동시에 생성"""
        results = {
            'success': True,
            'documents': [],
            'generated_at': datetime.now().isoformat()
        }
        
        # 상업송장 생성
        invoice_result = self.generate_commercial_invoice(data)
        if invoice_result.get('success'):
            results['documents'].append({
                'type': 'commercial_invoice',
                'name': '상업송장',
                'filename': invoice_result['filename'],
                'filepath': invoice_result['filepath'],
                'download_url': f'/api/download/{invoice_result["filename"]}'
            })
        else:
            results['success'] = False
            results['error_messages'] = results.get('error_messages', [])
            results['error_messages'].append(f"상업송장 생성 실패: {invoice_result.get('message')}")
        
        # 포장명세서 생성
        packing_result = self.generate_packing_list(data)
        if packing_result.get('success'):
            results['documents'].append({
                'type': 'packing_list',
                'name': '포장명세서',
                'filename': packing_result['filename'],
                'filepath': packing_result['filepath'],
                'download_url': f'/api/download/{packing_result["filename"]}'
            })
        else:
            results['success'] = False
            results['error_messages'] = results.get('error_messages', [])
            results['error_messages'].append(f"포장명세서 생성 실패: {packing_result.get('message')}")
        
        return results