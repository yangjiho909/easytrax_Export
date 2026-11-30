#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
🧠 스마트 템플릿 매핑 시스템
- 관리자가 공식 PDF 템플릿을 미리 업로드
- 필드 위치를 한번만 매핑해둠
- 사용자 데이터를 자동으로 해당 위치에 매핑
- DB 기반 템플릿 관리
"""

import os
import json
import sqlite3
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple
from pathlib import Path
import logging

try:
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.lib.units import mm
    import PyPDF2
    from PIL import Image
    PDF_LIBS_AVAILABLE = True
except ImportError:
    PDF_LIBS_AVAILABLE = False
    print("⚠️ PDF 라이브러리가 필요합니다: pip install reportlab PyPDF2 Pillow")

class SmartTemplateMapper:
    """스마트 템플릿 매핑 시스템"""
    
    def __init__(self, db_path: str = "template_mappings.db"):
        self.db_path = db_path
        self.templates_dir = "uploaded_templates"
        self.output_dir = "generated_smart_documents"
        
        # 디렉토리 생성
        for dir_path in [self.templates_dir, self.output_dir]:
            Path(dir_path).mkdir(parents=True, exist_ok=True)
        
        # DB 초기화
        self._init_database()
        
        # 로깅 설정
        logging.basicConfig(level=logging.INFO)
        self.logger = logging.getLogger(__name__)
    
    def _init_database(self):
        """데이터베이스 초기화"""
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # 템플릿 정보 테이블
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS templates (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL,
                    description TEXT,
                    file_path TEXT NOT NULL,
                    category TEXT,
                    source_organization TEXT,
                    upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    is_active BOOLEAN DEFAULT 1
                )
            ''')
            
            # 필드 매핑 테이블
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS field_mappings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    template_id INTEGER,
                    field_name TEXT NOT NULL,
                    x_position REAL NOT NULL,
                    y_position REAL NOT NULL,
                    width REAL DEFAULT 100,
                    height REAL DEFAULT 20,
                    font_size INTEGER DEFAULT 10,
                    field_type TEXT DEFAULT 'text',
                    is_required BOOLEAN DEFAULT 1,
                    FOREIGN KEY (template_id) REFERENCES templates (id)
                )
            ''')
            
            conn.commit()
            self.logger.info("✅ 데이터베이스 초기화 완료")
    
    def upload_template(self, template_name: str, pdf_file_path: str, 
                       description: str = "", category: str = "수출서류",
                       source_org: str = "") -> bool:
        """
        관리자용: 공식 PDF 템플릿 업로드
        
        Args:
            template_name: 템플릿 이름 (예: "한국무역협회_상업송장")
            pdf_file_path: 업로드할 PDF 파일 경로
            description: 템플릿 설명
            category: 카테고리 (수출서류, 영양성분표, 인증서 등)
            source_org: 발행기관 (한국무역협회, 대한상공회의소 등)
        """
        
        if not os.path.exists(pdf_file_path):
            self.logger.error(f"❌ PDF 파일이 존재하지 않습니다: {pdf_file_path}")
            return False
        
        try:
            # 파일을 시스템에 복사
            import shutil
            file_extension = os.path.splitext(pdf_file_path)[1]
            target_filename = f"{template_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}{file_extension}"
            target_path = os.path.join(self.templates_dir, target_filename)
            shutil.copy2(pdf_file_path, target_path)
            
            # DB에 템플릿 정보 저장
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO templates (name, description, file_path, category, source_organization)
                    VALUES (?, ?, ?, ?, ?)
                ''', (template_name, description, target_path, category, source_org))
                
                template_id = cursor.lastrowid
                conn.commit()
            
            self.logger.info(f"✅ 템플릿 업로드 성공: {template_name} (ID: {template_id})")
            return True
            
        except Exception as e:
            self.logger.error(f"❌ 템플릿 업로드 실패: {e}")
            return False
    
    def map_template_fields(self, template_name: str, field_mappings: Dict[str, Dict]) -> bool:
        """
        관리자용: 템플릿 필드 위치 매핑
        
        Args:
            template_name: 템플릿 이름
            field_mappings: 필드 매핑 정보
                {
                    "invoice_number": {"x": 150, "y": 750, "width": 100, "font_size": 10},
                    "issue_date": {"x": 300, "y": 750, "width": 80, "font_size": 10},
                    ...
                }
        """
        
        try:
            # 템플릿 ID 조회
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT id FROM templates WHERE name = ? AND is_active = 1', (template_name,))
                result = cursor.fetchone()
                
                if not result:
                    self.logger.error(f"❌ 템플릿을 찾을 수 없습니다: {template_name}")
                    return False
                
                template_id = result[0]
                
                # 기존 필드 매핑 삭제
                cursor.execute('DELETE FROM field_mappings WHERE template_id = ?', (template_id,))
                
                # 새 필드 매핑 저장
                for field_name, mapping in field_mappings.items():
                    cursor.execute('''
                        INSERT INTO field_mappings 
                        (template_id, field_name, x_position, y_position, width, height, font_size, field_type, is_required)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        template_id,
                        field_name,
                        mapping.get('x', 50),
                        mapping.get('y', 700),
                        mapping.get('width', 100),
                        mapping.get('height', 20),
                        mapping.get('font_size', 10),
                        mapping.get('field_type', 'text'),
                        mapping.get('is_required', True)
                    ))
                
                conn.commit()
                
            self.logger.info(f"✅ 필드 매핑 완료: {template_name} ({len(field_mappings)}개 필드)")
            return True
            
        except Exception as e:
            self.logger.error(f"❌ 필드 매핑 실패: {e}")
            return False
    
    def generate_document_from_template(self, template_name: str, user_data: Dict[str, Any]) -> Optional[str]:
        """
        사용자용: 템플릿 기반 서류 자동 생성
        
        Args:
            template_name: 사용할 템플릿 이름
            user_data: 사용자가 입력한 데이터
                {
                    "invoice_number": "INV-2024-001",
                    "issue_date": "2024-12-27",
                    "exporter_name": "한국수출(주)",
                    ...
                }
        
        Returns:
            생성된 PDF 파일 경로 or None
        """
        
        try:
            # 템플릿 및 필드 매핑 조회
            template_info = self._get_template_info(template_name)
            if not template_info:
                return None
            
            field_mappings = self._get_field_mappings(template_info['id'])
            if not field_mappings:
                self.logger.warning(f"⚠️ 필드 매핑이 없습니다: {template_name}")
                return None
            
            # 출력 파일 경로 생성
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_filename = f"{template_name}_자동생성_{timestamp}.pdf"
            output_path = os.path.join(self.output_dir, output_filename)
            
            # PDF 생성
            success = self._create_filled_pdf(
                template_info['file_path'], 
                output_path, 
                user_data, 
                field_mappings
            )
            
            if success:
                self.logger.info(f"✅ 서류 자동 생성 완료: {output_path}")
                return output_path
            else:
                return None
                
        except Exception as e:
            self.logger.error(f"❌ 서류 생성 실패: {e}")
            return None
    
    def _get_template_info(self, template_name: str) -> Optional[Dict]:
        """템플릿 정보 조회"""
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, name, description, file_path, category, source_organization
                FROM templates 
                WHERE name = ? AND is_active = 1
            ''', (template_name,))
            
            result = cursor.fetchone()
            if result:
                return {
                    'id': result[0],
                    'name': result[1], 
                    'description': result[2],
                    'file_path': result[3],
                    'category': result[4],
                    'source_organization': result[5]
                }
            return None
    
    def _get_field_mappings(self, template_id: int) -> List[Dict]:
        """필드 매핑 정보 조회"""
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT field_name, x_position, y_position, width, height, font_size, field_type, is_required
                FROM field_mappings 
                WHERE template_id = ?
            ''', (template_id,))
            
            results = cursor.fetchall()
            return [{
                'field_name': row[0],
                'x_position': row[1],
                'y_position': row[2], 
                'width': row[3],
                'height': row[4],
                'font_size': row[5],
                'field_type': row[6],
                'is_required': row[7]
            } for row in results]
    
    def _create_filled_pdf(self, template_path: str, output_path: str, 
                          user_data: Dict, field_mappings: List[Dict]) -> bool:
        """템플릿에 사용자 데이터를 매핑하여 PDF 생성"""
        
        if not PDF_LIBS_AVAILABLE:
            self.logger.error("❌ PDF 라이브러리가 필요합니다.")
            return False
        
        try:
            # 템플릿 PDF 위에 데이터 오버레이
            packet = canvas.Canvas(output_path, pagesize=A4)
            
            # 한글 폰트 설정
            try:
                korean_fonts = [
                    "C:/Windows/Fonts/malgun.ttf",
                    "C:/Windows/Fonts/gulim.ttc"
                ]
                for font_path in korean_fonts:
                    if os.path.exists(font_path):
                        pdfmetrics.registerFont(TTFont('KoreanFont', font_path))
                        packet.setFont('KoreanFont', 10)
                        break
                else:
                    packet.setFont('Helvetica', 10)
            except:
                packet.setFont('Helvetica', 10)
            
            # 필드 매핑에 따라 데이터 배치
            for mapping in field_mappings:
                field_name = mapping['field_name']
                
                if field_name in user_data:
                    value = str(user_data[field_name])
                    
                    # 폰트 크기 설정
                    font_size = mapping.get('font_size', 10)
                    packet.setFontSize(font_size)
                    
                    # 좌표 계산 (PDF는 아래에서 위로 좌표계)
                    x = mapping['x_position']
                    y = mapping['y_position']
                    
                    # 텍스트 그리기
                    packet.drawString(x, y, value)
                    
                    self.logger.debug(f"필드 매핑: {field_name} = {value} at ({x}, {y})")
            
            packet.save()
            
            # 템플릿과 데이터를 합쳐서 최종 PDF 생성
            if os.path.exists(template_path):
                return self._merge_pdfs(template_path, output_path)
            else:
                self.logger.info("템플릿 파일이 없어 데이터만으로 PDF 생성")
                return True
                
        except Exception as e:
            self.logger.error(f"❌ PDF 생성 실패: {e}")
            return False
    
    def _merge_pdfs(self, template_path: str, data_path: str) -> bool:
        """템플릿 PDF와 데이터 PDF 병합"""
        
        try:
            # PyPDF2를 사용한 PDF 병합
            with open(template_path, 'rb') as template_file:
                template_pdf = PyPDF2.PdfReader(template_file)
                with open(data_path, 'rb') as data_file:
                    data_pdf = PyPDF2.PdfReader(data_file)
                    
                    # 첫 페이지 병합
                    template_page = template_pdf.pages[0]
                    data_page = data_pdf.pages[0]
                    template_page.merge_page(data_page)
                    
                    # 최종 PDF 저장
                    writer = PyPDF2.PdfWriter()
                    writer.add_page(template_page)
                    
                    with open(data_path, 'wb') as output_file:
                        writer.write(output_file)
            
            return True
            
        except Exception as e:
            self.logger.error(f"❌ PDF 병합 실패: {e}")
            return False
    
    def list_available_templates(self) -> List[Dict]:
        """사용 가능한 템플릿 목록"""
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT name, description, category, source_organization, upload_date
                FROM templates 
                WHERE is_active = 1
                ORDER BY upload_date DESC
            ''')
            
            results = cursor.fetchall()
            return [{
                'name': row[0],
                'description': row[1],
                'category': row[2],
                'source_organization': row[3],
                'upload_date': row[4]
            } for row in results]
    
    def setup_demo_templates(self):
        """데모용 템플릿 설정"""
        
        print("🏗️ 데모 템플릿 설정 중...")
        
        # 상업송장 필드 매핑
        commercial_invoice_mapping = {
            "invoice_number": {"x": 150, "y": 750, "width": 100, "font_size": 10},
            "issue_date": {"x": 350, "y": 750, "width": 80, "font_size": 10},
            "exporter_name": {"x": 50, "y": 700, "width": 200, "font_size": 12},
            "exporter_address": {"x": 50, "y": 680, "width": 200, "font_size": 9},
            "importer_name": {"x": 350, "y": 700, "width": 200, "font_size": 12},
            "importer_address": {"x": 350, "y": 680, "width": 200, "font_size": 9},
            "product_description": {"x": 50, "y": 600, "width": 150, "font_size": 10},
            "quantity": {"x": 220, "y": 600, "width": 60, "font_size": 10},
            "unit_price": {"x": 300, "y": 600, "width": 80, "font_size": 10},
            "total_amount": {"x": 400, "y": 600, "width": 80, "font_size": 10},
            "incoterms": {"x": 50, "y": 500, "width": 100, "font_size": 10},
            "payment_terms": {"x": 200, "y": 500, "width": 100, "font_size": 10}
        }
        
        # 영양성분표 필드 매핑
        nutrition_label_mapping = {
            "product_name": {"x": 50, "y": 280, "width": 150, "font_size": 12},
            "serving_size": {"x": 50, "y": 250, "width": 80, "font_size": 10},
            "calories": {"x": 150, "y": 220, "width": 50, "font_size": 10},
            "carbohydrate": {"x": 50, "y": 190, "width": 50, "font_size": 9},
            "protein": {"x": 120, "y": 190, "width": 50, "font_size": 9},
            "fat": {"x": 190, "y": 190, "width": 50, "font_size": 9},
            "sodium": {"x": 50, "y": 160, "width": 50, "font_size": 9},
            "manufacturer": {"x": 50, "y": 100, "width": 150, "font_size": 10},
            "expiry_date": {"x": 50, "y": 70, "width": 100, "font_size": 10}
        }
        
        # 템플릿 매핑 설정
        mappings = [
            ("한국무역협회_상업송장", commercial_invoice_mapping),
            ("식약처_영양성분표", nutrition_label_mapping)
        ]
        
        for template_name, mapping in mappings:
            if self.map_template_fields(template_name, mapping):
                print(f"✅ {template_name} 필드 매핑 완료")
            else:
                print(f"❌ {template_name} 필드 매핑 실패")
    
    def demo_test(self):
        """데모 테스트"""
        
        print("🧪 스마트 템플릿 매핑 시스템 데모")
        print("=" * 50)
        
        # 데모 템플릿 설정
        self.setup_demo_templates()
        
        # 사용자 테스트 데이터
        test_data = {
            "invoice_number": "INV-2024-001",
            "issue_date": "2024-12-27",
            "exporter_name": "한국수출식품(주)",
            "exporter_address": "서울시 강남구 테헤란로 123",
            "importer_name": "China Food Import Co., Ltd",
            "importer_address": "Beijing, China, 100001",
            "product_description": "한국 라면 (Korean Instant Noodles)",
            "quantity": "1,000박스",
            "unit_price": "USD 5.00",
            "total_amount": "USD 5,000.00",
            "incoterms": "FOB Seoul",
            "payment_terms": "L/C at sight"
        }
        
        # 영양성분표 테스트 데이터
        nutrition_data = {
            "product_name": "신라면",
            "serving_size": "1봉지(120g)",
            "calories": "510kcal",
            "carbohydrate": "80g", 
            "protein": "10g",
            "fat": "16g",
            "sodium": "1790mg",
            "manufacturer": "농심(주)",
            "expiry_date": "2025-12-31"
        }
        
        # 템플릿 목록 출력
        print("\n📋 사용 가능한 템플릿:")
        templates = self.list_available_templates()
        for template in templates:
            print(f"   📄 {template['name']} ({template['category']})")
        
        # 서류 자동 생성 테스트
        print("\n🔧 자동 서류 생성 테스트...")
        
        # 상업송장 생성
        result1 = self.generate_document_from_template("한국무역협회_상업송장", test_data)
        if result1:
            print(f"✅ 상업송장 생성: {result1}")
        
        # 영양성분표 생성  
        result2 = self.generate_document_from_template("식약처_영양성분표", nutrition_data)
        if result2:
            print(f"✅ 영양성분표 생성: {result2}")
        
        print("\n🎯 데모 테스트 완료!")

def main():
    """메인 실행"""
    mapper = SmartTemplateMapper()
    mapper.demo_test()

if __name__ == "__main__":
    main()
