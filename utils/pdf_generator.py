#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
PDF 라벨 생성기
"""

import os
import shutil
from datetime import datetime
from PyPDF2 import PdfReader, PdfWriter
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter, A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import black
import tempfile
import logging

logger = logging.getLogger(__name__)

class PDFLabelGenerator:
    """PDF 라벨 생성기"""
    
    def __init__(self):
        self.template_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'templates', 'official')
        self.output_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'nutrition_labels')
        
        # 출력 디렉토리 생성
        os.makedirs(self.output_dir, exist_ok=True)
        
        # 폰트 설정 (한글 지원)
        self.setup_fonts()
    
    def setup_fonts(self):
        """폰트 설정"""
        try:
            # 시스템 기본 폰트 사용 시도 (한글 지원)
            # Windows의 경우 맑은 고딕 폰트
            font_paths = [
                'C:/Windows/Fonts/malgun.ttf',  # 맑은 고딕
                'C:/Windows/Fonts/arial.ttf',   # Arial (영어)
            ]
            
            for font_path in font_paths:
                if os.path.exists(font_path):
                    font_name = os.path.basename(font_path).split('.')[0]
                    try:
                        pdfmetrics.registerFont(TTFont(font_name, font_path))
                        self.font_name = font_name
                        logger.info(f"폰트 등록 성공: {font_name}")
                        break
                    except Exception as e:
                        logger.warning(f"폰트 등록 실패 {font_path}: {e}")
            else:
                # 기본 폰트 사용
                self.font_name = 'Helvetica'
                logger.info("기본 폰트 사용: Helvetica")
                
        except Exception as e:
            logger.error(f"폰트 설정 실패: {e}")
            self.font_name = 'Helvetica'
    
    def generate_nutrition_label(self, label_data, target_country='중국'):
        """영양성분표 라벨 생성"""
        try:
            # 템플릿 파일 경로
            template_path = os.path.join(self.template_dir, 'nutrition_label_official.pdf')
            
            if not os.path.exists(template_path):
                logger.warning(f"템플릿 파일 없음: {template_path}")
                return self._create_new_nutrition_label(label_data, target_country)
            
            # 기존 템플릿을 복사하여 필드 채우기
            return self._fill_template_fields(template_path, label_data, target_country)
            
        except Exception as e:
            logger.error(f"영양성분표 생성 실패: {e}")
            # 폴백: 새로운 PDF 생성
            return self._create_new_nutrition_label(label_data, target_country)
    
    def _fill_template_fields(self, template_path, label_data, target_country):
        """템플릿 PDF에 필드 채우기"""
        try:
            # 임시 파일 생성
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            output_filename = f"nutrition_label_{target_country}_{timestamp}.pdf"
            output_path = os.path.join(self.output_dir, output_filename)
            
            # 템플릿 복사
            shutil.copy2(template_path, output_path)
            
            # 새로운 내용으로 오버레이 생성
            with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as overlay_buffer:
                overlay_path = overlay_buffer.name
            
            try:
                self._create_overlay(overlay_path, label_data, target_country)
                
                # 템플릿과 오버레이 병합
                self._merge_pdfs(template_path, overlay_path, output_path)
            finally:
                # 임시 파일 정리
                if os.path.exists(overlay_path):
                    try:
                        os.unlink(overlay_path)
                    except Exception as e:
                        logger.warning(f"임시 파일 삭제 실패: {e}")
            
            logger.info(f"라벨 생성 완료: {output_path}")
            return {
                'filename': output_filename,
                'filepath': output_path,
                'target_country': target_country,
                'generated_at': datetime.now().isoformat(),
                'status': 'completed'
            }
            
        except Exception as e:
            logger.error(f"템플릿 필드 채우기 실패: {e}")
            raise
    
    def _create_overlay(self, overlay_path, label_data, target_country):
        """오버레이 PDF 생성 (템플릿 위에 텍스트 추가)"""
        try:
            c = canvas.Canvas(overlay_path, pagesize=A4)
            width, height = A4
            
            # 폰트 설정
            c.setFont(self.font_name, 10)
            c.setFillColor(black)
            
            # 라벨 데이터 매핑 (템플릿의 필드 위치에 맞춰 조정 필요)
            y_position = height - 100  # 시작 위치
            line_height = 20
            
            # 제품명
            if label_data.get('product_name'):
                c.drawString(100, y_position, f"제품명: {label_data['product_name']}")
                y_position -= line_height
            
            # 제조업체
            if label_data.get('manufacturer'):
                c.drawString(100, y_position, f"제조업체: {label_data['manufacturer']}")
                y_position -= line_height
            
            # 원재료
            if label_data.get('ingredients'):
                c.drawString(100, y_position, f"원재료: {label_data['ingredients']}")
                y_position -= line_height
            
            # 영양정보
            nutrition_facts = label_data.get('nutrition_facts', {})
            if nutrition_facts:
                c.drawString(100, y_position, "영양정보:")
                y_position -= line_height
                
                for key, value in nutrition_facts.items():
                    if value:
                        c.drawString(120, y_position, f"  {key}: {value}")
                        y_position -= line_height
            
            # 알레르기 정보
            if label_data.get('allergens'):
                allergens = ', '.join(label_data['allergens']) if isinstance(label_data['allergens'], list) else label_data['allergens']
                c.drawString(100, y_position, f"알레르기 유발요소: {allergens}")
                y_position -= line_height
            
            # 유통기한
            if label_data.get('expiry_date'):
                c.drawString(100, y_position, f"유통기한: {label_data['expiry_date']}")
                y_position -= line_height
            
            # 원산지
            if label_data.get('origin'):
                c.drawString(100, y_position, f"원산지: {label_data['origin']}")
                y_position -= line_height
            
            # 내용량
            if label_data.get('net_weight'):
                c.drawString(100, y_position, f"내용량: {label_data['net_weight']}")
                y_position -= line_height
            
            c.save()
            logger.info(f"오버레이 생성 완료: {overlay_path}")
            
        except Exception as e:
            logger.error(f"오버레이 생성 실패: {e}")
            raise
    
    def _merge_pdfs(self, template_path, overlay_path, output_path):
        """PDF 병합"""
        try:
            template_reader = PdfReader(template_path)
            overlay_reader = PdfReader(overlay_path)
            writer = PdfWriter()
            
            # 첫 페이지만 처리 (필요에 따라 확장 가능)
            if len(template_reader.pages) > 0 and len(overlay_reader.pages) > 0:
                template_page = template_reader.pages[0]
                overlay_page = overlay_reader.pages[0]
                
                # 오버레이 적용
                template_page.merge_page(overlay_page)
                writer.add_page(template_page)
            
            # 파일 저장
            with open(output_path, 'wb') as output_file:
                writer.write(output_file)
            
            logger.info(f"PDF 병합 완료: {output_path}")
            
        except Exception as e:
            logger.error(f"PDF 병합 실패: {e}")
            raise
    
    def _create_new_nutrition_label(self, label_data, target_country):
        """새로운 영양성분표 PDF 생성 (템플릿이 없을 때)"""
        try:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            output_filename = f"nutrition_label_{target_country}_{timestamp}.pdf"
            output_path = os.path.join(self.output_dir, output_filename)
            
            c = canvas.Canvas(output_path, pagesize=A4)
            width, height = A4
            
            # 제목
            c.setFont(self.font_name, 16)
            c.drawCentredString(width/2, height - 50, f"영양성분표 ({target_country})")
            
            # 내용
            c.setFont(self.font_name, 12)
            y_position = height - 100
            line_height = 25
            
            # 기본 정보 추가
            fields = [
                ('제품명', label_data.get('product_name', '')),
                ('제조업체', label_data.get('manufacturer', '')),
                ('원재료', label_data.get('ingredients', '')),
                ('원산지', label_data.get('origin', '')),
                ('내용량', label_data.get('net_weight', '')),
                ('유통기한', label_data.get('expiry_date', '')),
            ]
            
            for field_name, field_value in fields:
                if field_value:
                    c.drawString(50, y_position, f"{field_name}: {field_value}")
                    y_position -= line_height
            
            # 영양정보
            nutrition_facts = label_data.get('nutrition_facts', {})
            if nutrition_facts:
                y_position -= 10
                c.drawString(50, y_position, "영양정보:")
                y_position -= line_height
                
                for key, value in nutrition_facts.items():
                    if value:
                        c.drawString(70, y_position, f"{key}: {value}")
                        y_position -= 20
            
            # 알레르기 정보
            if label_data.get('allergens'):
                y_position -= 10
                allergens = ', '.join(label_data['allergens']) if isinstance(label_data['allergens'], list) else label_data['allergens']
                c.drawString(50, y_position, f"알레르기 유발요소: {allergens}")
            
            c.save()
            
            logger.info(f"새 라벨 생성 완료: {output_path}")
            return {
                'filename': output_filename,
                'filepath': output_path,
                'target_country': target_country,
                'generated_at': datetime.now().isoformat(),
                'status': 'completed'
            }
            
        except Exception as e:
            logger.error(f"새 라벨 생성 실패: {e}")
            raise