"""
영양정보 라벨 생성기
생성일: 2025-01-28
작성자: AI Assistant

주요 기능:
1. 한국어/중국어 영양성분표 라벨 생성
2. PIL 기반 이미지 생성
3. API 기반 고품질 이미지 생성
4. 다양한 라벨 템플릿 지원
"""

import os
import json
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont
import requests
from io import BytesIO
import logging

# 로거 설정
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class NutritionLabelGenerator:
    """영양정보 라벨 생성기"""
    
    def __init__(self, output_dir="nutrition_labels"):
        """초기화"""
        self.output_dir = output_dir
        self._ensure_output_dir()
        self._load_fonts()
        
    def _ensure_output_dir(self):
        """출력 디렉토리 생성"""
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)
            logger.info(f"📁 출력 디렉토리 생성: {self.output_dir}")
    
    def _load_fonts(self):
        """폰트 로딩"""
        try:
            # Windows 기본 폰트 시도
            font_paths = [
                "C:/Windows/Fonts/malgun.ttf",  # 맑은 고딕
                "C:/Windows/Fonts/gulim.ttf",   # 굴림
                "C:/Windows/Fonts/arial.ttf",   # Arial
            ]
            
            self.fonts = {}
            for size in [12, 14, 16, 18, 20, 24]:
                font_loaded = False
                for font_path in font_paths:
                    try:
                        if os.path.exists(font_path):
                            self.fonts[size] = ImageFont.truetype(font_path, size)
                            font_loaded = True
                            break
                    except Exception as e:
                        continue
                
                if not font_loaded:
                    # 기본 폰트 사용
                    self.fonts[size] = ImageFont.load_default()
                    
            logger.info("✅ 폰트 로딩 완료")
            
        except Exception as e:
            logger.warning(f"⚠️ 폰트 로딩 실패, 기본 폰트 사용: {e}")
            # 기본 폰트로 대체
            self.fonts = {}
            for size in [12, 14, 16, 18, 20, 24]:
                self.fonts[size] = ImageFont.load_default()
    
    def generate_korean_label(self, product_info):
        """한국어 영양성분표 라벨 생성"""
        try:
            # 이미지 크기 (A4 비율)
            width, height = 600, 800
            
            # 이미지 생성
            img = Image.new('RGB', (width, height), color='white')
            draw = ImageDraw.Draw(img)
            
            # 색상 정의
            header_color = '#2E7D32'  # 진한 녹색
            text_color = '#000000'    # 검은색
            border_color = '#CCCCCC'  # 연한 회색
            
            y_pos = 20  # 시작 위치
            
            # 1. 제목
            title = "영양성분표"
            draw.text((width//2 - 80, y_pos), title, fill=header_color, font=self.fonts[24])
            y_pos += 50
            
            # 2. 제품명
            product_name = product_info.get('product_name', '제품명 미입력')
            draw.text((20, y_pos), f"제품명: {product_name}", fill=text_color, font=self.fonts[18])
            y_pos += 40
            
            # 3. 제조사 정보
            manufacturer = product_info.get('manufacturer', '제조사 미입력')
            draw.text((20, y_pos), f"제조사: {manufacturer}", fill=text_color, font=self.fonts[14])
            y_pos += 30
            
            # 4. 원산지
            origin = product_info.get('origin', '원산지 미입력')
            draw.text((20, y_pos), f"원산지: {origin}", fill=text_color, font=self.fonts[14])
            y_pos += 30
            
            # 5. 유통기한
            expiry_date = product_info.get('expiry_date', '유통기한 미입력')
            draw.text((20, y_pos), f"유통기한: {expiry_date}", fill=text_color, font=self.fonts[14])
            y_pos += 50
            
            # 6. 영양성분 테이블
            nutrition = product_info.get('nutrition', {})
            if nutrition:
                # 테이블 헤더
                draw.text((20, y_pos), "영양성분 (1회 제공량당)", fill=header_color, font=self.fonts[16])
                y_pos += 30
                
                # 테이블 구분선
                draw.line([(20, y_pos), (width-20, y_pos)], fill=border_color, width=2)
                y_pos += 20
                
                # 영양성분 항목들
                nutrition_items = [
                    ('열량', nutrition.get('열량', nutrition.get('칼로리', 'N/A'))),
                    ('단백질', nutrition.get('단백질', 'N/A')),
                    ('지방', nutrition.get('지방', 'N/A')),
                    ('탄수화물', nutrition.get('탄수화물', 'N/A')),
                    ('나트륨', nutrition.get('나트륨', 'N/A')),
                    ('당류', nutrition.get('당류', 'N/A'))
                ]
                
                for name, value in nutrition_items:
                    draw.text((40, y_pos), f"{name}: {value}", fill=text_color, font=self.fonts[14])
                    y_pos += 25
            
            y_pos += 30
            
            # 7. 성분 정보
            ingredients = product_info.get('ingredients', [])
            if ingredients:
                draw.text((20, y_pos), "주요 성분:", fill=header_color, font=self.fonts[16])
                y_pos += 25
                
                ingredients_text = ", ".join(ingredients)
                # 긴 텍스트 줄바꿈 처리
                max_width = width - 60
                words = ingredients_text.split()
                lines = []
                current_line = ""
                
                for word in words:
                    test_line = current_line + " " + word if current_line else word
                    if draw.textlength(test_line, font=self.fonts[12]) < max_width:
                        current_line = test_line
                    else:
                        if current_line:
                            lines.append(current_line)
                        current_line = word
                
                if current_line:
                    lines.append(current_line)
                
                for line in lines:
                    draw.text((40, y_pos), line, fill=text_color, font=self.fonts[12])
                    y_pos += 20
            
            y_pos += 30
            
            # 8. 알레르기 정보
            allergy_ingredients = product_info.get('allergy_ingredients', [])
            if allergy_ingredients:
                draw.text((20, y_pos), "알레르기 성분:", fill='#D32F2F', font=self.fonts[16])
                y_pos += 25
                allergy_text = ", ".join(allergy_ingredients)
                draw.text((40, y_pos), allergy_text, fill='#D32F2F', font=self.fonts[14])
                y_pos += 30
            
            # 9. 보관방법
            storage_method = product_info.get('storage_method', '')
            if storage_method:
                draw.text((20, y_pos), "보관방법:", fill=header_color, font=self.fonts[16])
                y_pos += 25
                draw.text((40, y_pos), storage_method, fill=text_color, font=self.fonts[12])
                y_pos += 30
            
            # 10. 제조사 정보
            address = product_info.get('address', '')
            phone = product_info.get('phone', '')
            if address or phone:
                draw.text((20, y_pos), "제조사 정보:", fill=header_color, font=self.fonts[16])
                y_pos += 25
                if address:
                    draw.text((40, y_pos), f"주소: {address}", fill=text_color, font=self.fonts[12])
                    y_pos += 20
                if phone:
                    draw.text((40, y_pos), f"연락처: {phone}", fill=text_color, font=self.fonts[12])
            
            # 테두리 그리기
            draw.rectangle([(10, 10), (width-10, height-10)], outline=border_color, width=3)
            
            # 파일 저장
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"korean_label_{timestamp}.png"
            filepath = os.path.join(self.output_dir, filename)
            
            img.save(filepath)
            logger.info(f"✅ 한국어 라벨 생성 완료: {filepath}")
            
            return filepath
            
        except Exception as e:
            logger.error(f"❌ 한국어 라벨 생성 실패: {e}")
            return None
    
    def generate_chinese_label(self, product_info):
        """중국어 영양성분표 라벨 생성"""
        try:
            # 이미지 크기
            width, height = 600, 800
            
            # 이미지 생성
            img = Image.new('RGB', (width, height), color='white')
            draw = ImageDraw.Draw(img)
            
            # 색상 정의
            header_color = '#1976D2'  # 파란색
            text_color = '#000000'
            border_color = '#CCCCCC'
            
            y_pos = 20
            
            # 1. 제목 (중국어)
            title = "营养成分表"
            draw.text((width//2 - 80, y_pos), title, fill=header_color, font=self.fonts[24])
            y_pos += 50
            
            # 2. 제품명
            product_name = product_info.get('product_name', '产品名称未输入')
            draw.text((20, y_pos), f"产品名称: {product_name}", fill=text_color, font=self.fonts[18])
            y_pos += 40
            
            # 3. 제조사 정보
            manufacturer = product_info.get('manufacturer', '制造商未输入')
            draw.text((20, y_pos), f"制造商: {manufacturer}", fill=text_color, font=self.fonts[14])
            y_pos += 30
            
            # 4. 원산지
            origin = product_info.get('origin', '原产地未输入')
            draw.text((20, y_pos), f"原产地: {origin}", fill=text_color, font=self.fonts[14])
            y_pos += 30
            
            # 5. 유통기한
            expiry_date = product_info.get('expiry_date', '保质期未输入')
            draw.text((20, y_pos), f"保质期: {expiry_date}", fill=text_color, font=self.fonts[14])
            y_pos += 50
            
            # 6. 영양성분 테이블 (중국어)
            nutrition = product_info.get('nutrition', {})
            if nutrition:
                draw.text((20, y_pos), "营养成分 (每份)", fill=header_color, font=self.fonts[16])
                y_pos += 30
                
                draw.line([(20, y_pos), (width-20, y_pos)], fill=border_color, width=2)
                y_pos += 20
                
                # 중국어 영양성분 항목들
                chinese_nutrition_items = [
                    ('热量', nutrition.get('열량', nutrition.get('칼로리', 'N/A'))),
                    ('蛋白质', nutrition.get('단백질', 'N/A')),
                    ('脂肪', nutrition.get('지방', 'N/A')),
                    ('碳水化合物', nutrition.get('탄수화물', 'N/A')),
                    ('钠', nutrition.get('나트륨', 'N/A')),
                    ('糖类', nutrition.get('당류', 'N/A'))
                ]
                
                for name, value in chinese_nutrition_items:
                    draw.text((40, y_pos), f"{name}: {value}", fill=text_color, font=self.fonts[14])
                    y_pos += 25
            
            y_pos += 30
            
            # 7. 성분 정보 (중국어)
            ingredients = product_info.get('ingredients', [])
            if ingredients:
                draw.text((20, y_pos), "主要成分:", fill=header_color, font=self.fonts[16])
                y_pos += 25
                
                ingredients_text = ", ".join(ingredients)
                max_width = width - 60
                words = ingredients_text.split()
                lines = []
                current_line = ""
                
                for word in words:
                    test_line = current_line + " " + word if current_line else word
                    if draw.textlength(test_line, font=self.fonts[12]) < max_width:
                        current_line = test_line
                    else:
                        if current_line:
                            lines.append(current_line)
                        current_line = word
                
                if current_line:
                    lines.append(current_line)
                
                for line in lines:
                    draw.text((40, y_pos), line, fill=text_color, font=self.fonts[12])
                    y_pos += 20
            
            y_pos += 30
            
            # 8. 알레르기 정보 (중국어)
            allergy_ingredients = product_info.get('allergy_ingredients', [])
            if allergy_ingredients:
                draw.text((20, y_pos), "过敏原成分:", fill='#D32F2F', font=self.fonts[16])
                y_pos += 25
                allergy_text = ", ".join(allergy_ingredients)
                draw.text((40, y_pos), allergy_text, fill='#D32F2F', font=self.fonts[14])
                y_pos += 30
            
            # 9. 보관방법 (중국어)
            storage_method = product_info.get('storage_method', '')
            if storage_method:
                draw.text((20, y_pos), "保存方法:", fill=header_color, font=self.fonts[16])
                y_pos += 25
                draw.text((40, y_pos), storage_method, fill=text_color, font=self.fonts[12])
                y_pos += 30
            
            # 10. 제조사 정보 (중국어)
            address = product_info.get('address', '')
            phone = product_info.get('phone', '')
            if address or phone:
                draw.text((20, y_pos), "制造商信息:", fill=header_color, font=self.fonts[16])
                y_pos += 25
                if address:
                    draw.text((40, y_pos), f"地址: {address}", fill=text_color, font=self.fonts[12])
                    y_pos += 20
                if phone:
                    draw.text((40, y_pos), f"联系方式: {phone}", fill=text_color, font=self.fonts[12])
            
            # 테두리 그리기
            draw.rectangle([(10, 10), (width-10, height-10)], outline=border_color, width=3)
            
            # 파일 저장
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"chinese_label_{timestamp}.png"
            filepath = os.path.join(self.output_dir, filename)
            
            img.save(filepath)
            logger.info(f"✅ 중국어 라벨 생성 완료: {filepath}")
            
            return filepath
            
        except Exception as e:
            logger.error(f"❌ 중국어 라벨 생성 실패: {e}")
            return None

class APIImageGenerator:
    """API 기반 고품질 이미지 생성기"""
    
    def __init__(self, api_key=None):
        """초기화"""
        self.api_key = api_key or os.getenv('OPENAI_API_KEY')
        self.output_dir = "nutrition_labels"
        self._ensure_output_dir()
    
    def _ensure_output_dir(self):
        """출력 디렉토리 생성"""
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)
    
    def generate_professional_label(self, product_info, language='korean'):
        """전문적인 라벨 이미지 생성 (API 사용)"""
        try:
            if not self.api_key:
                logger.warning("⚠️ API 키가 없어서 기본 라벨 생성기를 사용합니다")
                # API 키가 없으면 기본 생성기 사용
                basic_generator = NutritionLabelGenerator()
                if language == 'chinese':
                    return basic_generator.generate_chinese_label(product_info)
                else:
                    return basic_generator.generate_korean_label(product_info)
            
            # 프롬프트 생성
            product_name = product_info.get('product_name', '제품명')
            manufacturer = product_info.get('manufacturer', '제조사')
            nutrition = product_info.get('nutrition', {})
            
            if language == 'chinese':
                prompt = f"""
                创建一个专业的中文营养成分表标签:
                - 产品名称: {product_name}
                - 制造商: {manufacturer}
                - 营养成分: {json.dumps(nutrition, ensure_ascii=False)}
                - 设计风格: 现代、清晰、符合中国食品标签标准
                - 包含所有必要的营养信息
                - 使用适当的颜色和字体
                """
            else:
                prompt = f"""
                전문적인 한국어 영양성분표 라벨 이미지를 생성하세요:
                - 제품명: {product_name}
                - 제조사: {manufacturer}
                - 영양성분: {json.dumps(nutrition, ensure_ascii=False)}
                - 디자인: 현대적이고 깔끔하며 한국 식품 라벨 기준에 맞춤
                - 모든 필수 영양정보 포함
                - 적절한 색상과 폰트 사용
                """
            
            # 여기서는 실제 API 호출 대신 플레이스홀더 구현
            # 실제 구현시에는 OpenAI DALL-E나 다른 이미지 생성 API 사용
            logger.info("🎨 API 이미지 생성 요청 중...")
            
            # 임시로 기본 생성기 사용
            basic_generator = NutritionLabelGenerator()
            if language == 'chinese':
                return basic_generator.generate_chinese_label(product_info)
            else:
                return basic_generator.generate_korean_label(product_info)
                
        except Exception as e:
            logger.error(f"❌ API 이미지 생성 실패: {e}")
            return None

def main():
    """테스트 실행"""
    print("🧪 영양정보 라벨 생성기 테스트")
    
    # 테스트 데이터
    test_product_info = {
        "product_name": "한국 라면",
        "manufacturer": "한국식품(주)",
        "origin": "대한민국",
        "expiry_date": "2026-12-31",
        "nutrition": {
            "열량": "400 kcal",
            "단백질": "12g",
            "지방": "15g",
            "탄수화물": "60g",
            "나트륨": "800mg",
            "당류": "5g"
        },
        "ingredients": ["면류(밀가루, 소금)", "분말스프", "건조야채", "조미료", "향신료"],
        "allergy_ingredients": ["밀", "대두"],
        "storage_method": "직사광선을 피해 서늘한 곳에 보관",
        "address": "서울특별시 강남구 테헤란로 123",
        "phone": "02-1234-5678"
    }
    
    # 라벨 생성기 초기화
    generator = NutritionLabelGenerator()
    
    # 한국어 라벨 생성
    print("\n1. 한국어 라벨 생성 중...")
    korean_label = generator.generate_korean_label(test_product_info)
    if korean_label:
        print(f"✅ 한국어 라벨 생성 완료: {korean_label}")
    
    # 중국어 라벨 생성
    print("\n2. 중국어 라벨 생성 중...")
    chinese_label = generator.generate_chinese_label(test_product_info)
    if chinese_label:
        print(f"✅ 중국어 라벨 생성 완료: {chinese_label}")
    
    print("\n🎉 라벨 생성 테스트 완료!")

if __name__ == "__main__":
    main()
