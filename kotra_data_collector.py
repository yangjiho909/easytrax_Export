#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
📊 KOTRA 데이터 수집기
- KOTRA 웹사이트 크롤링
- 통관거부사례 데이터 수집
- 시장정보 데이터 수집
- 중국-미국 전용 데이터 수집
"""

import requests
import json
import pandas as pd
from datetime import datetime, timedelta
import time
import os
from typing import Dict, List, Optional
import logging
from bs4 import BeautifulSoup
import re

class KOTRADataCollector:
    """KOTRA 데이터 수집 클래스"""
    
    def __init__(self):
        self.base_url = "https://www.kotra.or.kr"
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'ko-KR,ko;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1'
        })
        
        # 로깅 설정
        logging.basicConfig(level=logging.INFO)
        self.logger = logging.getLogger(__name__)
        
        # 데이터 저장 디렉토리
        self.data_dir = "data/kotra"
        os.makedirs(self.data_dir, exist_ok=True)
    
    def collect_customs_rejection_cases(self, country: str, product: str = "라면") -> Dict:
        """KOTRA 통관거부사례 수집"""
        
        try:
            self.logger.info(f"KOTRA 통관거부사례 수집 시작: {country} {product}")
            
            # KOTRA 통관거부사례 페이지 URL
            url = f"{self.base_url}/customs/customsList.do"
            
            # 검색 파라미터
            params = {
                'searchType': 'product',
                'searchKeyword': product,
                'country': country,
                'fromDate': (datetime.now() - timedelta(days=365)).strftime('%Y-%m-%d'),
                'toDate': datetime.now().strftime('%Y-%m-%d')
            }
            
            response = self.session.get(url, params=params)
            response.raise_for_status()
            
            # HTML 파싱
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # 통관거부사례 테이블 파싱
            cases = []
            table = soup.find('table', class_='tbl_list')
            
            if table:
                rows = table.find_all('tr')[1:]  # 헤더 제외
                
                for row in rows:
                    cells = row.find_all('td')
                    if len(cells) >= 6:
                        case = {
                            "발생일": cells[0].get_text(strip=True),
                            "품목": cells[1].get_text(strip=True),
                            "원산지": cells[2].get_text(strip=True),
                            "수입국": cells[3].get_text(strip=True),
                            "거부사유": cells[4].get_text(strip=True),
                            "조치사항": cells[5].get_text(strip=True),
                            "HS코드": cells[6].get_text(strip=True) if len(cells) > 6 else "",
                            "관세청": cells[7].get_text(strip=True) if len(cells) > 7 else ""
                        }
                        cases.append(case)
            
            # 결과 데이터 구성
            result = {
                "국가": country,
                "제품": product,
                "수집_시간": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "총_건수": len(cases),
                "사례_목록": cases,
                "데이터_출처": "KOTRA 웹사이트 크롤링"
            }
            
            # 파일 저장
            filename = f"kotra_customs_{country}_{product}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            filepath = os.path.join(self.data_dir, filename)
            
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            
            self.logger.info(f"통관거부사례 수집 완료: {len(cases)}건, 저장: {filepath}")
            return result
            
        except Exception as e:
            self.logger.error(f"통관거부사례 수집 실패: {e}")
            return self._get_fallback_customs_data(country, product)
    
    def collect_market_information(self, country: str, industry: str = "식품") -> Dict:
        """KOTRA 시장정보 수집"""
        
        try:
            self.logger.info(f"KOTRA 시장정보 수집 시작: {country} {industry}")
            
            # KOTRA 시장정보 페이지 URL
            url = f"{self.base_url}/market/marketInfo.do"
            
            # 검색 파라미터
            params = {
                'country': country,
                'industry': industry,
                'searchType': 'market'
            }
            
            response = self.session.get(url, params=params)
            response.raise_for_status()
            
            # HTML 파싱
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # 시장정보 추출
            market_info = {
                "시장_규모": "",
                "성장률": "",
                "주요_트렌드": [],
                "규제_정보": [],
                "진출_전략": [],
                "주요_기업": [],
                "시장_기회": []
            }
            
            # 시장규모 정보 추출
            size_element = soup.find('div', class_='market-size')
            if size_element:
                market_info["시장_규모"] = size_element.get_text(strip=True)
            
            # 성장률 정보 추출
            growth_element = soup.find('div', class_='growth-rate')
            if growth_element:
                market_info["성장률"] = growth_element.get_text(strip=True)
            
            # 트렌드 정보 추출
            trends = soup.find_all('div', class_='trend-item')
            for trend in trends:
                market_info["주요_트렌드"].append(trend.get_text(strip=True))
            
            # 규제정보 추출
            regulations = soup.find_all('div', class_='regulation-item')
            for regulation in regulations:
                market_info["규제_정보"].append(regulation.get_text(strip=True))
            
            # 결과 데이터 구성
            result = {
                "국가": country,
                "산업": industry,
                "수집_시간": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "시장정보": market_info,
                "데이터_출처": "KOTRA 웹사이트 크롤링"
            }
            
            # 파일 저장
            filename = f"kotra_market_{country}_{industry}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            filepath = os.path.join(self.data_dir, filename)
            
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            
            self.logger.info(f"시장정보 수집 완료: {country} {industry}, 저장: {filepath}")
            return result
            
        except Exception as e:
            self.logger.error(f"시장정보 수집 실패: {e}")
            return self._get_fallback_market_data(country, industry)
    
    def collect_trade_statistics(self, country: str, product: str) -> Dict:
        """KOTRA 무역통계 수집"""
        
        try:
            self.logger.info(f"KOTRA 무역통계 수집 시작: {country} {product}")
            
            # KOTRA 무역통계 페이지 URL
            url = f"{self.base_url}/trade/statistics.do"
            
            # 검색 파라미터
            params = {
                'country': country,
                'product': product,
                'year': datetime.now().year
            }
            
            response = self.session.get(url, params=params)
            response.raise_for_status()
            
            # HTML 파싱
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # 무역통계 추출
            trade_stats = {
                "연도별_통계": [],
                "월별_통계": [],
                "수출액": 0,
                "수입액": 0,
                "무역수지": 0,
                "주요_수출품목": [],
                "주요_수입품목": []
            }
            
            # 연도별 통계 추출
            yearly_table = soup.find('table', class_='yearly-stats')
            if yearly_table:
                rows = yearly_table.find_all('tr')[1:]  # 헤더 제외
                for row in rows:
                    cells = row.find_all('td')
                    if len(cells) >= 4:
                        yearly_stat = {
                            "연도": cells[0].get_text(strip=True),
                            "수출액": cells[1].get_text(strip=True),
                            "수입액": cells[2].get_text(strip=True),
                            "무역수지": cells[3].get_text(strip=True)
                        }
                        trade_stats["연도별_통계"].append(yearly_stat)
            
            # 월별 통계 추출
            monthly_table = soup.find('table', class_='monthly-stats')
            if monthly_table:
                rows = monthly_table.find_all('tr')[1:]  # 헤더 제외
                for row in rows:
                    cells = row.find_all('td')
                    if len(cells) >= 4:
                        monthly_stat = {
                            "월": cells[0].get_text(strip=True),
                            "수출액": cells[1].get_text(strip=True),
                            "수입액": cells[2].get_text(strip=True),
                            "무역수지": cells[3].get_text(strip=True)
                        }
                        trade_stats["월별_통계"].append(monthly_stat)
            
            # 결과 데이터 구성
            result = {
                "국가": country,
                "제품": product,
                "수집_시간": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "무역통계": trade_stats,
                "데이터_출처": "KOTRA 웹사이트 크롤링"
            }
            
            # 파일 저장
            filename = f"kotra_trade_{country}_{product}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            filepath = os.path.join(self.data_dir, filename)
            
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            
            self.logger.info(f"무역통계 수집 완료: {country} {product}, 저장: {filepath}")
            return result
            
        except Exception as e:
            self.logger.error(f"무역통계 수집 실패: {e}")
            return self._get_fallback_trade_data(country, product)
    
    def collect_china_us_integrated_data(self, product: str = "라면") -> Dict:
        """중국-미국 통합 데이터 수집"""
        
        self.logger.info(f"중국-미국 통합 데이터 수집 시작: {product}")
        
        # 중국 데이터 수집
        china_customs = self.collect_customs_rejection_cases("중국", product)
        china_market = self.collect_market_information("중국", "식품")
        china_trade = self.collect_trade_statistics("중국", product)
        
        # 미국 데이터 수집
        us_customs = self.collect_customs_rejection_cases("미국", product)
        us_market = self.collect_market_information("미국", "식품")
        us_trade = self.collect_trade_statistics("미국", product)
        
        # 통합 데이터 구성
        integrated_data = {
            "제품": product,
            "수집_시간": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "중국": {
                "통관거부사례": china_customs,
                "시장정보": china_market,
                "무역통계": china_trade
            },
            "미국": {
                "통관거부사례": us_customs,
                "시장정보": us_market,
                "무역통계": us_trade
            },
            "비교_분석": {
                "시장_규모_비교": {
                    "중국": china_market.get("시장정보", {}).get("시장_규모", "정보 없음"),
                    "미국": us_market.get("시장정보", {}).get("시장_규모", "정보 없음")
                },
                "통관거부_건수": {
                    "중국": china_customs.get("총_건수", 0),
                    "미국": us_customs.get("총_건수", 0)
                },
                "무역수지": {
                    "중국": china_trade.get("무역통계", {}).get("무역수지", 0),
                    "미국": us_trade.get("무역통계", {}).get("무역수지", 0)
                }
            },
            "데이터_출처": "KOTRA 웹사이트 크롤링"
        }
        
        # 파일 저장
        filename = f"kotra_china_us_integrated_{product}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        filepath = os.path.join(self.data_dir, filename)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(integrated_data, f, ensure_ascii=False, indent=2)
        
        self.logger.info(f"중국-미국 통합 데이터 수집 완료: {filepath}")
        return integrated_data
    
    def _get_fallback_customs_data(self, country: str, product: str) -> Dict:
        """통관거부사례 폴백 데이터"""
        
        return {
            "국가": country,
            "제품": product,
            "수집_시간": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "총_건수": 0,
            "사례_목록": [],
            "데이터_출처": "KOTRA 웹사이트 크롤링 (폴백)",
            "상태": "크롤링 실패 - 폴백 데이터 사용"
        }
    
    def _get_fallback_market_data(self, country: str, industry: str) -> Dict:
        """시장정보 폴백 데이터"""
        
        return {
            "국가": country,
            "산업": industry,
            "수집_시간": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "시장정보": {
                "시장_규모": "정보 없음",
                "성장률": "정보 없음",
                "주요_트렌드": [],
                "규제_정보": [],
                "진출_전략": [],
                "주요_기업": [],
                "시장_기회": []
            },
            "데이터_출처": "KOTRA 웹사이트 크롤링 (폴백)",
            "상태": "크롤링 실패 - 폴백 데이터 사용"
        }
    
    def _get_fallback_trade_data(self, country: str, product: str) -> Dict:
        """무역통계 폴백 데이터"""
        
        return {
            "국가": country,
            "제품": product,
            "수집_시간": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "무역통계": {
                "연도별_통계": [],
                "월별_통계": [],
                "수출액": 0,
                "수입액": 0,
                "무역수지": 0,
                "주요_수출품목": [],
                "주요_수입품목": []
            },
            "데이터_출처": "KOTRA 웹사이트 크롤링 (폴백)",
            "상태": "크롤링 실패 - 폴백 데이터 사용"
        }

def main():
    """KOTRA 데이터 수집기 테스트"""
    
    print("📊 KOTRA 데이터 수집기 테스트")
    print("=" * 50)
    
    # KOTRA 데이터 수집기 인스턴스 생성
    collector = KOTRADataCollector()
    
    # 중국-미국 통합 데이터 수집
    print("📊 중국-미국 통합 데이터 수집 중...")
    integrated_data = collector.collect_china_us_integrated_data("라면")
    
    print(f"✅ 통합 데이터 수집 완료!")
    print(f"📁 저장된 파일: {integrated_data.get('수집_시간', '')}")
    
    # 결과 요약 출력
    china_cases = integrated_data["중국"]["통관거부사례"]["총_건수"]
    us_cases = integrated_data["미국"]["통관거부사례"]["총_건수"]
    
    print(f"\n📈 결과 요약:")
    print(f"- 중국 통관거부사례: {china_cases}건")
    print(f"- 미국 통관거부사례: {us_cases}건")
    print(f"- 중국 시장규모: {integrated_data['중국']['시장정보']['시장정보']['시장_규모']}")
    print(f"- 미국 시장규모: {integrated_data['미국']['시장정보']['시장정보']['시장_규모']}")

if __name__ == "__main__":
    main()
