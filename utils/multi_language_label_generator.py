#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
다국어 라벨 생성기 (중국어, 영어)
"""

import os
import json
from datetime import datetime
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.enums import TA_CENTER, TA_LEFT
import logging

logger = logging.getLogger(__name__)

class MultiLanguageLabelGenerator:
    """다국어 영양성분표 생성기"""
    
    def __init__(self):
        self.output_dir = 'generated_pdfs'
        os.makedirs(self.output_dir, exist_ok=True)
        
        # 폰트 설정
        self.setup_fonts()
        
        # 번역 사전
        self.translations = self._load_translations()
    
    def setup_fonts(self):
        """다국어 폰트 설정"""
        self.fonts = {
            'korean': 'Helvetica',  # 기본 폰트
            'english': 'Helvetica',
            'chinese': 'Helvetica'  # 기본값, 중국어 폰트 찾으면 교체
        }
        
        try:
            # Windows 한국어 폰트 등록
            korean_fonts = [
                'C:/Windows/Fonts/malgun.ttf',     # 맑은 고딕
                'C:/Windows/Fonts/gulim.ttc',      # 굴림
                'C:/Windows/Fonts/batang.ttc',     # 바탕
                'C:/Windows/Fonts/msyh.ttc',       # Microsoft YaHei (한글 지원)
            ]
            
            for font_path in korean_fonts:
                if os.path.exists(font_path):
                    try:
                        pdfmetrics.registerFont(TTFont('KoreanFont', font_path))
                        self.fonts['korean'] = 'KoreanFont'
                        logger.info(f"한국어 폰트 등록 성공: {font_path}")
                        break
                    except Exception as e:
                        logger.warning(f"한국어 폰트 등록 실패 {font_path}: {e}")
                        
            # Windows 중국어 폰트 등록
            chinese_fonts = [
                'C:/Windows/Fonts/msyh.ttc',  # Microsoft YaHei
                'C:/Windows/Fonts/simsun.ttc',  # SimSun
                'C:/Windows/Fonts/simhei.ttf'   # SimHei
            ]
            
            for font_path in chinese_fonts:
                if os.path.exists(font_path):
                    try:
                        pdfmetrics.registerFont(TTFont('ChineseFont', font_path))
                        self.fonts['chinese'] = 'ChineseFont'
                        logger.info(f"중국어 폰트 등록 성공: {font_path}")
                        break
                    except Exception as e:
                        logger.warning(f"중국어 폰트 등록 실패 {font_path}: {e}")
                        
        except Exception as e:
            logger.warning(f"중국어 폰트 설정 실패: {e}")
    
    def _load_translations(self):
        """번역 사전 로드"""
        return {
            'chinese': {
                # 제목
                'nutrition_facts': '营养标签',
                'per_serving': '每份',
                'servings_per_package': '每包装份数',
                
                # 기본 정보
                'product_name': '产品名称',
                'manufacturer': '制造商',
                'origin': '原产地',
                'net_weight': '净重',
                'ingredients': '配料',
                'allergens': '过敏原信息',
                'expiry_date': '保质期',
                
                # 영양성분
                'calories': '热量',
                'protein': '蛋白质',
                'fat': '脂肪',
                'carbs': '碳水化合物',
                'sugar': '糖',
                'sodium': '钠',
                'fiber': '纤维',
                'calcium': '钙',
                'iron': '铁',
                'vitamin_c': '维生素C',
                
                # 단위
                'kcal': '千卡',
                'g': '克',
                'mg': '毫克',
                'mcg': '微克'
            },
            'english': {
                # 제목
                'nutrition_facts': 'Nutrition Facts',
                'per_serving': 'Per serving',
                'servings_per_package': 'Servings per package',
                
                # 기본 정보
                'product_name': 'Product Name',
                'manufacturer': 'Manufacturer',
                'origin': 'Origin',
                'net_weight': 'Net Weight',
                'ingredients': 'Ingredients',
                'allergens': 'Allergen Information',
                'expiry_date': 'Expiration Date',
                
                # 영양성분
                'calories': 'Calories',
                'protein': 'Protein',
                'fat': 'Total Fat',
                'carbs': 'Total Carbohydrates',
                'sugar': 'Sugars',
                'sodium': 'Sodium',
                'fiber': 'Dietary Fiber',
                'calcium': 'Calcium',
                'iron': 'Iron',
                'vitamin_c': 'Vitamin C',
                
                # 단위
                'kcal': 'kcal',
                'g': 'g',
                'mg': 'mg',
                'mcg': 'mcg'
            }
        }
    
    def translate_text(self, text, target_language):
        """텍스트 번역"""
        if target_language == 'korean' or target_language not in self.translations:
            return text
        
        trans_dict = self.translations[target_language]
        
        # 키-값 매핑으로 번역
        for key, translated in trans_dict.items():
            if key in text.lower():
                return translated
        
        return trans_dict.get(text.lower(), text)
    
    def generate_label(self, label_data, target_country, language):
        """다국어 라벨 생성"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{language}_nutrition_label_{target_country}_{timestamp}.pdf"
        filepath = os.path.join(self.output_dir, filename)

        # 출력 디렉토리 확인 및 생성
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir, exist_ok=True)
            logger.info(f"출력 디렉토리 생성: {self.output_dir}")

        # PDF 생성 전 로그
        logger.info(f"PDF 생성 시작: {filepath}")

        # PDF 생성
        doc = SimpleDocTemplate(filepath, pagesize=A4,
                               rightMargin=20*mm, leftMargin=20*mm,
                               topMargin=20*mm, bottomMargin=20*mm)
        
        # 스타일 설정
        styles = getSampleStyleSheet()
        font_name = self.fonts.get(language, 'Helvetica')
        
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Title'],
            fontName=font_name,
            fontSize=18,
            alignment=TA_CENTER,
            spaceAfter=20
        )
        
        heading_style = ParagraphStyle(
            'CustomHeading',
            parent=styles['Heading2'],
            fontName=font_name,
            fontSize=14,
            spaceAfter=10
        )
        
        normal_style = ParagraphStyle(
            'CustomNormal',
            parent=styles['Normal'],
            fontName=font_name,
            fontSize=11,
            spaceAfter=6
        )
        
        # PDF 내용 구성
        story = []
        
        # 제목
        title = self.translate_text('nutrition_facts', language)
        if language == 'chinese':
            title += f" ({target_country}标准)"
        elif language == 'english':
            title += f" ({target_country} Standard)"
        
        story.append(Paragraph(title, title_style))
        story.append(Spacer(1, 10*mm))
        
        # 제품 정보
        product_name = label_data.get('product_name', 'Unknown Product')
        story.append(Paragraph(f"<b>{self.translate_text('product_name', language)}:</b> {product_name}", normal_style))
        
        manufacturer = label_data.get('manufacturer', 'Unknown Manufacturer')
        story.append(Paragraph(f"<b>{self.translate_text('manufacturer', language)}:</b> {manufacturer}", normal_style))
        
        net_weight = label_data.get('net_weight', '100g')
        story.append(Paragraph(f"<b>{self.translate_text('net_weight', language)}:</b> {net_weight}", normal_style))
        
        origin = label_data.get('origin', 'Korea')
        story.append(Paragraph(f"<b>{self.translate_text('origin', language)}:</b> {origin}", normal_style))
        
        story.append(Spacer(1, 10*mm))
        
        # 영양성분표
        story.append(Paragraph(f"<b>{self.translate_text('nutrition_facts', language)}</b>", heading_style))
        
        # 영양성분 데이터 처리
        nutrition_facts = label_data.get('nutrition_facts', {})
        
        nutrition_data = [
            [f"<b>{self.translate_text('nutrition_facts', language)}</b>", "<b>Per 100g</b>"]
        ]
        
        # 칼로리
        calories = nutrition_facts.get('calories', '500kcal')
        nutrition_data.append([
            self.translate_text('calories', language),
            calories.replace('kcal', self.translate_text('kcal', language))
        ])
        
        # 단백질
        protein = nutrition_facts.get('protein', '10g')
        nutrition_data.append([
            self.translate_text('protein', language),
            protein
        ])
        
        # 지방
        fat = nutrition_facts.get('fat', '15g')
        nutrition_data.append([
            self.translate_text('fat', language),
            fat
        ])
        
        # 나트륨
        sodium = nutrition_facts.get('sodium', '1200mg')
        nutrition_data.append([
            self.translate_text('sodium', language),
            sodium.replace('mg', self.translate_text('mg', language))
        ])
        
        # 영양성분표 테이블
        nutrition_table = Table(nutrition_data, colWidths=[80*mm, 40*mm])
        nutrition_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, -1), font_name),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))
        
        story.append(nutrition_table)
        story.append(Spacer(1, 10*mm))
        
        # 원재료
        ingredients = label_data.get('ingredients', 'Not specified')
        story.append(Paragraph(f"<b>{self.translate_text('ingredients', language)}:</b> {ingredients}", normal_style))
        
        # 알레르기 정보
        allergens = label_data.get('allergens', [])
        if allergens:
            allergen_text = ', '.join(allergens) if isinstance(allergens, list) else str(allergens)
            story.append(Paragraph(f"<b>{self.translate_text('allergens', language)}:</b> {allergen_text}", normal_style))
        
        # PDF 생성
        try:
            doc.build(story)

            # 파일 생성 확인
            if os.path.exists(filepath):
                file_size = os.path.getsize(filepath)
                logger.info(f"PDF 생성 성공: {filepath} ({file_size} bytes)")
            else:
                logger.error(f"PDF 파일이 생성되지 않음: {filepath}")
                raise Exception(f"PDF 파일 생성 실패: {filepath}")

        except Exception as e:
            logger.error(f"PDF 생성 중 오류: {e}")
            raise e

        # 반환 정보
        return {
            'filename': filename,
            'filepath': filepath,
            'target_country': target_country,
            'language': language,
            'generated_at': datetime.now().isoformat(),
            'status': 'completed'
        }