#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
🏥 식약처(MFDS) 실제 공공데이터 API 연동
- 식품영양성분DB정보 API
- 통합식품영양성분정보표준데이터 API
"""

import requests
import json
import pandas as pd
from datetime import datetime
import time
import os
from typing import Dict, List, Optional
import logging

class MFDSRealAPI:
    """식약처 실제 공공데이터 API 클래스"""

    def __init__(self, service_key: str = None):
        self.service_key = service_key or os.getenv('DATA_GO_KR_API_KEY')
        self.base_url = "http://apis.data.go.kr/1470000"
        self.session = requests.Session()

        # 로깅 설정
        logging.basicConfig(level=logging.INFO)
        self.logger = logging.getLogger(__name__)

        if not self.service_key:
            self.logger.error("공공데이터포털 API 키가 필요합니다!")
            self.logger.info("1. https://www.data.go.kr 회원가입")
            self.logger.info("2. 식품영양성분DB정보 API 서비스 신청")

    def get_food_nutrition_info(self, food_name: str = "라면") -> Dict:
        """식품영양성분 정보 조회 - 실제 API"""

        try:
            if not self.service_key:
                return self._get_fallback_nutrition_data(food_name)

            # 실제 식약처 식품영양성분DB API 엔드포인트
            url = f"{self.base_url}/FoodNtrCpntDbInqireService/getFoodNtrCpntDbInqireList"

            params = {
                'serviceKey': self.service_key,
                'pageNo': 1,
                'numOfRows': 10,
                'type': 'json',
                'FOOD_NM_KR': food_name
            }

            response = self.session.get(url, params=params)
            response.raise_for_status()

            data = response.json()

            # 데이터 정제
            processed_data = self._process_nutrition_data(data, food_name)

            self.logger.info(f"식품영양성분 조회 완료: {food_name}")
            return processed_data

        except requests.exceptions.RequestException as e:
            self.logger.error(f"식약처 API 호출 실패: {e}")
            return self._get_fallback_nutrition_data(food_name)
        except Exception as e:
            self.logger.error(f"영양성분 조회 중 오류: {e}")
            return self._get_fallback_nutrition_data(food_name)

    def get_food_standard_data(self, food_code: str = None) -> Dict:
        """통합식품영양성분정보표준데이터 조회"""

        try:
            if not self.service_key:
                return self._get_fallback_standard_data(food_code)

            # 식품영양성분 표준데이터 API
            url = f"{self.base_url}/FoodNtrItvntDbInqireService/getFoodNtrItvntDbInqireList"

            params = {
                'serviceKey': self.service_key,
                'pageNo': 1,
                'numOfRows': 100,
                'type': 'json'
            }

            if food_code:
                params['FOOD_CD'] = food_code

            response = self.session.get(url, params=params)
            response.raise_for_status()

            data = response.json()

            processed_data = self._process_standard_data(data, food_code)

            self.logger.info(f"표준 영양성분 데이터 조회 완료")
            return processed_data

        except Exception as e:
            self.logger.error(f"표준데이터 조회 실패: {e}")
            return self._get_fallback_standard_data(food_code)

    def search_food_by_manufacturer(self, manufacturer: str = "농심") -> Dict:
        """제조사별 식품 검색"""

        try:
            if not self.service_key:
                return self._get_fallback_manufacturer_data(manufacturer)

            url = f"{self.base_url}/FoodNtrCpntDbInqireService/getFoodNtrCpntDbInqireList"

            params = {
                'serviceKey': self.service_key,
                'pageNo': 1,
                'numOfRows': 50,
                'type': 'json',
                'ENTRPS_NM': manufacturer
            }

            response = self.session.get(url, params=params)
            response.raise_for_status()

            data = response.json()

            processed_data = self._process_manufacturer_data(data, manufacturer)

            self.logger.info(f"제조사별 검색 완료: {manufacturer}")
            return processed_data

        except Exception as e:
            self.logger.error(f"제조사별 검색 실패: {e}")
            return self._get_fallback_manufacturer_data(manufacturer)

    def _process_nutrition_data(self, data: Dict, food_name: str) -> Dict:
        """영양성분 데이터 정제"""

        processed = {
            "식품명": food_name,
            "조회_시간": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "데이터_출처": "식약처 공공데이터포털",
            "상태": "성공",
            "영양성분_목록": []
        }

        # API 응답 구조에 따라 데이터 추출
        if 'body' in data and 'items' in data['body']:
            items = data['body']['items']

            if items:
                for item in items:
                    nutrition_item = {
                        "식품코드": item.get('FOOD_CD', ''),
                        "식품명": item.get('FOOD_NM_KR', ''),
                        "식품분류": item.get('FOOD_CLSF_NM', ''),
                        "제조사": item.get('ENTRPS_NM', ''),
                        "영양성분": {
                            "에너지(kcal)": item.get('AMT_NUM1', ''),
                            "탄수화물(g)": item.get('AMT_NUM7', ''),
                            "단백질(g)": item.get('AMT_NUM3', ''),
                            "지방(g)": item.get('AMT_NUM4', ''),
                            "당류(g)": item.get('AMT_NUM8', ''),
                            "나트륨(mg)": item.get('AMT_NUM12', ''),
                            "콜레스테롤(mg)": item.get('AMT_NUM5', ''),
                            "포화지방산(g)": item.get('AMT_NUM6', ''),
                            "트랜스지방산(g)": item.get('AMT_NUM9', '')
                        },
                        "기준량": item.get('STANDARD_VALUE', ''),
                        "데이터생성일": item.get('DATA_CREATE_DATE', ''),
                        "수입여부": item.get('IMPORT_YN', ''),
                        "원산지": item.get('ORIGIN_NM', '')
                    }
                    processed["영양성분_목록"].append(nutrition_item)

        return processed

    def _process_standard_data(self, data: Dict, food_code: str) -> Dict:
        """표준데이터 정제"""

        processed = {
            "식품코드": food_code or "전체",
            "조회_시간": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "데이터_출처": "식약처 표준데이터",
            "상태": "성공",
            "표준_영양성분": []
        }

        if 'body' in data and 'items' in data['body']:
            items = data['body']['items']

            if items:
                for item in items:
                    standard_item = {
                        "식품코드": item.get('FOOD_CD', ''),
                        "식품명": item.get('FOOD_NM_KR', ''),
                        "영양성분(100g당)": {
                            "에너지": item.get('ENERC_KCAL', ''),
                            "수분": item.get('WATER_G', ''),
                            "단백질": item.get('PROT_G', ''),
                            "지질": item.get('FAT_G', ''),
                            "회분": item.get('ASH_G', ''),
                            "탄수화물": item.get('CHOCDF_G', ''),
                            "총당류": item.get('SUGAR_G', ''),
                            "칼슘": item.get('CA_MG', ''),
                            "철": item.get('FE_MG', ''),
                            "나트륨": item.get('NA_MG', ''),
                            "비타민C": item.get('VITC_MG', ''),
                            "비타민A": item.get('VITA_RAE_UG', '')
                        },
                        "분류체계": item.get('FOOD_GROUP_NM', ''),
                        "데이터출처": item.get('DB_GRP', '')
                    }
                    processed["표준_영양성분"].append(standard_item)

        return processed

    def _process_manufacturer_data(self, data: Dict, manufacturer: str) -> Dict:
        """제조사별 데이터 정제"""

        processed = {
            "제조사": manufacturer,
            "조회_시간": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "데이터_출처": "식약처 공공데이터포털",
            "상태": "성공",
            "제품_목록": []
        }

        if 'body' in data and 'items' in data['body']:
            items = data['body']['items']

            if items:
                for item in items:
                    product_item = {
                        "식품명": item.get('FOOD_NM_KR', ''),
                        "식품코드": item.get('FOOD_CD', ''),
                        "식품분류": item.get('FOOD_CLSF_NM', ''),
                        "제조사": item.get('ENTRPS_NM', ''),
                        "품목제조보고번호": item.get('PRDUCT_MANUF_REPORT_NO', ''),
                        "에너지": item.get('AMT_NUM1', ''),
                        "기준량": item.get('STANDARD_VALUE', ''),
                        "원산지": item.get('ORIGIN_NM', '')
                    }
                    processed["제품_목록"].append(product_item)

        return processed

    def _get_fallback_nutrition_data(self, food_name: str) -> Dict:
        """영양성분 폴백 데이터"""

        return {
            "식품명": food_name,
            "조회_시간": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "데이터_출처": "식약처 API (폴백)",
            "상태": "API 키 필요 - 폴백 데이터 사용",
            "영양성분_목록": [],
            "가이드": {
                "step1": "https://www.data.go.kr 접속",
                "step2": "식품영양성분DB정보 API 서비스 신청",
                "step3": "인증키 발급 후 환경변수 설정"
            }
        }

    def _get_fallback_standard_data(self, food_code: str) -> Dict:
        """표준데이터 폴백"""

        return {
            "식품코드": food_code or "전체",
            "조회_시간": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "데이터_출처": "식약처 API (폴백)",
            "상태": "API 키 필요",
            "표준_영양성분": []
        }

    def _get_fallback_manufacturer_data(self, manufacturer: str) -> Dict:
        """제조사별 폴백 데이터"""

        return {
            "제조사": manufacturer,
            "조회_시간": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "데이터_출처": "식약처 API (폴백)",
            "상태": "API 키 필요",
            "제품_목록": []
        }

def main():
    """식약처 실제 API 테스트"""

    print("🏥 식약처 실제 공공데이터 API 테스트")
    print("=" * 50)

    # API 인스턴스 생성
    api = MFDSRealAPI()

    # 식품영양성분 조회
    print("🍜 라면 영양성분 조회 중...")
    ramen_nutrition = api.get_food_nutrition_info("라면")
    print(json.dumps(ramen_nutrition, ensure_ascii=False, indent=2))

    print("\n🏭 농심 제품 검색 중...")
    nongshim_products = api.search_food_by_manufacturer("농심")
    print(json.dumps(nongshim_products, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()