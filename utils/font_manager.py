"""
폰트 관리 유틸리티 - Render 배포 환경 대응
Linux 서버에서 사용할 수 있는 대체 폰트 관리
"""
import os
import logging
import platform
from reportlab.lib.fonts import addMapping
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

logger = logging.getLogger(__name__)

class FontManager:
    """
    배포 환경에 맞는 폰트 관리 클래스
    Windows의 C:/Windows/Fonts 경로를 Linux 대체 폰트로 변경
    """
    
    def __init__(self):
        self.fonts = {
            'korean': None,
            'chinese': None,
            'english': None
        }
        self.font_paths = self._get_font_paths()
    
    def _get_font_paths(self):
        """플랫폼에 따른 폰트 경로 반환"""
        system = platform.system()
        
        if system == 'Windows':
            return {
                'korean_paths': [
                    'C:/Windows/Fonts/malgun.ttf',
                    'C:/Windows/Fonts/malgunbd.ttf',
                    'C:/Windows/Fonts/gulim.ttc',
                ],
                'chinese_paths': [
                    'C:/Windows/Fonts/msyh.ttc',
                    'C:/Windows/Fonts/simsun.ttc',
                ],
                'english_paths': [
                    'C:/Windows/Fonts/arial.ttf',
                    'C:/Windows/Fonts/calibri.ttf',
                ]
            }
        else:  # Linux (Render 환경)
            return {
                'korean_paths': [
                    # Google Noto Fonts (무료, 오픈소스)
                    '/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc',
                    '/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf',
                    # 프로젝트 내 폰트 (별도 설치 시)
                    os.path.join(os.path.dirname(os.path.dirname(__file__)), 'fonts', 'NotoSansCJK-Regular.ttc'),
                ],
                'chinese_paths': [
                    '/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc',
                    '/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf',
                    os.path.join(os.path.dirname(os.path.dirname(__file__)), 'fonts', 'NotoSansCJK-Regular.ttc'),
                ],
                'english_paths': [
                    '/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf',
                    '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
                ]
            }
    
    def find_available_font(self, font_paths):
        """사용 가능한 폰트 파일 찾기"""
        for font_path in font_paths:
            if os.path.exists(font_path):
                logger.info(f"폰트 발견: {font_path}")
                return font_path
        
        logger.warning(f"폰트를 찾을 수 없음. 시도한 경로들: {font_paths}")
        return None
    
    def setup_fonts(self):
        """폰트 설정 및 등록"""
        try:
            # 한글 폰트 설정
            korean_font = self.find_available_font(self.font_paths['korean_paths'])
            if korean_font:
                pdfmetrics.registerFont(TTFont('KoreanFont', korean_font))
                self.fonts['korean'] = 'KoreanFont'
                logger.info("한글 폰트 등록 성공")
            else:
                # 대체 폰트로 기본 폰트 사용
                self.fonts['korean'] = 'Helvetica'
                logger.warning("한글 폰트 없음. Helvetica로 대체")
            
            # 중국어 폰트 설정
            chinese_font = self.find_available_font(self.font_paths['chinese_paths'])
            if chinese_font:
                pdfmetrics.registerFont(TTFont('ChineseFont', chinese_font))
                self.fonts['chinese'] = 'ChineseFont'
                logger.info("중국어 폰트 등록 성공")
            else:
                self.fonts['chinese'] = 'Helvetica'
                logger.warning("중국어 폰트 없음. Helvetica로 대체")
            
            # 영어 폰트 설정
            english_font = self.find_available_font(self.font_paths['english_paths'])
            if english_font:
                pdfmetrics.registerFont(TTFont('EnglishFont', english_font))
                self.fonts['english'] = 'EnglishFont'
                logger.info("영어 폰트 등록 성공")
            else:
                self.fonts['english'] = 'Helvetica'
                logger.info("기본 영어 폰트 사용: Helvetica")
            
            return True
            
        except Exception as e:
            logger.error(f"폰트 설정 실패: {e}")
            # 모든 폰트를 기본 폰트로 설정
            self.fonts = {
                'korean': 'Helvetica',
                'chinese': 'Helvetica', 
                'english': 'Helvetica'
            }
            return False
    
    def get_font(self, language='korean'):
        """언어별 폰트 반환"""
        return self.fonts.get(language, 'Helvetica')
    
    def get_all_fonts(self):
        """등록된 모든 폰트 정보 반환"""
        return self.fonts.copy()

# 전역 폰트 매니저 인스턴스
font_manager = FontManager()

def get_font_manager():
    """폰트 매니저 인스턴스 반환"""
    return font_manager

def setup_render_fonts():
    """Render 배포 환경용 폰트 설정 함수"""
    logger.info("Render 환경용 폰트 설정 시작...")
    success = font_manager.setup_fonts()
    
    if success:
        logger.info("폰트 설정 완료:")
        for lang, font in font_manager.get_all_fonts().items():
            logger.info(f"  {lang}: {font}")
    else:
        logger.warning("폰트 설정에 문제가 있었지만 기본 폰트로 대체됨")
    
    return font_manager