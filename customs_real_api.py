#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
🏢 관세청 실제 공공데이터 API 연동
- UNI-PASS API 연동
- HS 코드 조회 API
- 관세율 조회 API
"""

import requests
import json
import pandas as pd
from datetime import datetime
import time
import os
from typing import Dict, List, Optional
import logging

class CustomsRealAPI:
    """관세청 실제 공공데이터 API 클래스"""

    def __init__(self, service_key: str = None):
        self.service_key = service_key or os.getenv('UNIPASS_API_KEY')
        self.base_url = "https://unipass.customs.go.kr:38010/ext/rest"
        self.session = requests.Session()

        # 로깅 설정
        logging.basicConfig(level=logging.INFO)
        self.logger = logging.getLogger(__name__)

        if not self.service_key:
            self.logger.error("UNI-PASS API 키가 필요합니다!")
            self.logger.info("1. https://unipass.customs.go.kr 접속")
            self.logger.info("2. 개인통관 > Open API > 인증키 신청")
            self.logger.info("3. 승인 후 환경변수 UNIPASS_API_KEY 설정")

    def search_hs_code(self, product_name: str = "라면") -> Dict:
        """HS 코드 검색 - 실제 UNI-PASS API"""

        try:
            if not self.service_key:
                return self._get_fallback_hs_data(product_name)

            # 실제 UNI-PASS HS 코드 검색 API
            url = f"{self.base_url}/hsCodeSearchService/retrieveHsCodeList"

            params = {
                'crkyCn': self.service_key,
                'pageIndex': 1,
                'recordCountPerPage': 10,
                'hsCode': '',
                'hsCodeNm': product_name
            }

            response = self.session.get(url, params=params)
            response.raise_for_status()

            # XML 응답을 JSON으로 변환 (UNI-PASS는 XML 응답)
            data = self._xml_to_dict(response.text)

            processed_data = self._process_hs_code_data(data, product_name)

            self.logger.info(f"HS 코드 검색 완료: {product_name}")
            return processed_data

        except requests.exceptions.RequestException as e:
            self.logger.error(f"UNI-PASS API 호출 실패: {e}")
            return self._get_fallback_hs_data(product_name)
        except Exception as e:
            self.logger.error(f"HS 코드 검색 중 오류: {e}")
            return self._get_fallback_hs_data(product_name)

    def get_tariff_rate(self, hs_code: str = "1902303000") -> Dict:
        """관세율 조회 - 실제 API"""

        try:
            if not self.service_key:
                return self._get_fallback_tariff_data(hs_code)

            # UNI-PASS 관세율 조회 API
            url = f"{self.base_url}/tariffSearchService/retrieveTariffList"

            params = {
                'crkyCn': self.service_key,
                'pageIndex': 1,
                'recordCountPerPage': 10,
                'hsCode': hs_code
            }

            response = self.session.get(url, params=params)
            response.raise_for_status()

            data = self._xml_to_dict(response.text)

            processed_data = self._process_tariff_data(data, hs_code)

            self.logger.info(f"관세율 조회 완료: {hs_code}")
            return processed_data

        except Exception as e:
            self.logger.error(f"관세율 조회 실패: {e}")
            return self._get_fallback_tariff_data(hs_code)

    def get_import_declaration_info(self, bl_no: str = None) -> Dict:
        """수입신고 현황 조회"""

        try:
            if not self.service_key or not bl_no:
                return self._get_fallback_declaration_data(bl_no)

            # 수입신고 현황 조회 API
            url = f"{self.base_url}/importDeclarationService/retrieveImportDeclarationList"

            params = {
                'crkyCn': self.service_key,
                'pageIndex': 1,
                'recordCountPerPage': 10,
                'blNo': bl_no
            }

            response = self.session.get(url, params=params)
            response.raise_for_status()

            data = self._xml_to_dict(response.text)

            processed_data = self._process_declaration_data(data, bl_no)

            self.logger.info(f"수입신고 현황 조회 완료: {bl_no}")
            return processed_data

        except Exception as e:
            self.logger.error(f"수입신고 현황 조회 실패: {e}")
            return self._get_fallback_declaration_data(bl_no)

    def _xml_to_dict(self, xml_text: str) -> Dict:
        """XML을 딕셔너리로 변환 (간단한 구현)"""
        try:
            import xml.etree.ElementTree as ET
            root = ET.fromstring(xml_text)

            def element_to_dict(element):
                result = {}
                for child in element:
                    if len(child) == 0:
                        result[child.tag] = child.text
                    else:
                        result[child.tag] = element_to_dict(child)
                return result

            return element_to_dict(root)

        except Exception as e:
            self.logger.error(f"XML 파싱 실패: {e}")
            return {}

    def _process_hs_code_data(self, data: Dict, product_name: str) -> Dict:
        """HS 코드 데이터 정제"""

        processed = {
            "제품명": product_name,
            "조회_시간": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "데이터_출처": "관세청 UNI-PASS",
            "상태": "성공",
            "HS코드_목록": []
        }

        # UNI-PASS XML 응답 구조에 따라 데이터 추출
        if 'hsCodeSearchResultList' in data:
            hs_list = data['hsCodeSearchResultList']

            if isinstance(hs_list, dict) and 'hsCodeSearchResult' in hs_list:
                items = hs_list['hsCodeSearchResult']

                if not isinstance(items, list):
                    items = [items]

                for item in items:
                    hs_item = {
                        "HS코드": item.get('hsCode', ''),
                        "품목명": item.get('hsCodeNm', ''),
                        "품목분류": item.get('hsCodeClassification', ''),
                        "관세율": item.get('tariffRate', ''),
                        "기본세율": item.get('basicTariffRate', ''),
                        "WTO세율": item.get('wtoTariffRate', ''),
                        "FTA세율": item.get('ftaTariffRate', ''),
                        "단위": item.get('unit', ''),
                        "유효기간": item.get('validPeriod', '')
                    }
                    processed["HS코드_목록"].append(hs_item)

        return processed

    def _process_tariff_data(self, data: Dict, hs_code: str) -> Dict:
        """관세율 데이터 정제"""

        processed = {
            "HS코드": hs_code,
            "조회_시간": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "데이터_출처": "관세청 UNI-PASS",
            "상태": "성공",
            "관세율_정보": {}
        }

        if 'tariffSearchResultList' in data:
            tariff_list = data['tariffSearchResultList']

            if isinstance(tariff_list, dict) and 'tariffSearchResult' in tariff_list:
                item = tariff_list['tariffSearchResult']

                if isinstance(item, list) and len(item) > 0:
                    item = item[0]

                processed["관세율_정보"] = {
                    "HS코드": item.get('hsCode', ''),
                    "품목명": item.get('hsCodeNm', ''),
                    "기본세율": item.get('basicTariffRate', ''),
                    "WTO세율": item.get('wtoTariffRate', ''),
                    "특혜세율": item.get('preferentialTariffRate', ''),
                    "한시세율": item.get('temporaryTariffRate', ''),
                    "계절세율": item.get('seasonalTariffRate', ''),
                    "탄력세율": item.get('flexibleTariffRate', ''),
                    "단위": item.get('unit', ''),
                    "적용기간": item.get('applicationPeriod', '')
                }

        return processed

    def _process_declaration_data(self, data: Dict, bl_no: str) -> Dict:
        """수입신고 데이터 정제"""

        processed = {
            "BL번호": bl_no,
            "조회_시간": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "데이터_출처": "관세청 UNI-PASS",
            "상태": "성공",
            "신고_현황": []
        }

        if 'importDeclarationResultList' in data:
            decl_list = data['importDeclarationResultList']

            if isinstance(decl_list, dict) and 'importDeclarationResult' in decl_list:
                items = decl_list['importDeclarationResult']

                if not isinstance(items, list):
                    items = [items]

                for item in items:
                    decl_item = {
                        "신고번호": item.get('declarationNo', ''),
                        "신고일자": item.get('declarationDate', ''),
                        "수리일자": item.get('acceptanceDate', ''),
                        "신고구분": item.get('declarationType', ''),
                        "수입자": item.get('importer', ''),
                        "품목명": item.get('itemName', ''),
                        "HS코드": item.get('hsCode', ''),
                        "원산지": item.get('originCountry', ''),
                        "신고가격": item.get('declaredValue', ''),
                        "관세액": item.get('customsDuty', ''),
                        "처리상태": item.get('processStatus', '')
                    }
                    processed["신고_현황"].append(decl_item)

        return processed

    def _get_fallback_hs_data(self, product_name: str) -> Dict:
        """HS 코드 폴백 데이터"""

        return {
            "제품명": product_name,
            "조회_시간": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "데이터_출처": "관세청 API (폴백)",
            "상태": "API 키 필요 - 폴백 데이터 사용",
            "HS코드_목록": [],
            "가이드": {
                "step1": "https://unipass.customs.go.kr 접속",
                "step2": "개인통관 > Open API 메뉴",
                "step3": "인증키 신청 및 승인 대기",
                "step4": "환경변수 UNIPASS_API_KEY 설정"
            }
        }

    def _get_fallback_tariff_data(self, hs_code: str) -> Dict:
        """관세율 폴백 데이터"""

        return {
            "HS코드": hs_code,
            "조회_시간": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "데이터_출처": "관세청 API (폴백)",
            "상태": "API 키 필요",
            "관세율_정보": {}
        }

    def _get_fallback_declaration_data(self, bl_no: str) -> Dict:
        """수입신고 폴백 데이터"""

        return {
            "BL번호": bl_no or "미제공",
            "조회_시간": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "데이터_출처": "관세청 API (폴백)",
            "상태": "API 키 및 BL번호 필요",
            "신고_현황": []
        }

def main():
    """관세청 실제 API 테스트"""

    print("🏢 관세청 실제 공공데이터 API 테스트")
    print("=" * 50)

    # API 인스턴스 생성
    api = CustomsRealAPI()

    # HS 코드 검색
    print("🔍 라면 HS 코드 검색 중...")
    hs_result = api.search_hs_code("라면")
    print(json.dumps(hs_result, ensure_ascii=False, indent=2))

    print("\n💰 HS코드 1902303000 관세율 조회 중...")
    tariff_result = api.get_tariff_rate("1902303000")
    print(json.dumps(tariff_result, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()