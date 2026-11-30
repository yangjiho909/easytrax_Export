#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
🔄 실시간 규정 업데이트 모니터링 시스템
- 외부 API를 통한 실시간 규정 변경 감지
- 자동 알림 및 업데이트
- 규정 변경 이력 추적
- 영향도 분석
"""

import requests
import json
import time
import threading
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass
import logging
import sqlite3
import os

# 로깅 설정
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class RegulationUpdate:
    """규정 업데이트 정보"""
    id: str
    regulation_id: str
    update_type: str  # NEW, MODIFIED, DELETED, ENFORCEMENT
    old_value: Optional[str]
    new_value: Optional[str]
    source: str
    update_date: str
    impact_level: str  # LOW, MEDIUM, HIGH, CRITICAL
    affected_products: List[str]
    description: str
    url: Optional[str] = None

@dataclass
class MonitoringConfig:
    """모니터링 설정"""
    check_interval: int = 3600  # 초 단위 (기본 1시간)
    enabled_sources: List[str] = None
    notification_enabled: bool = True
    auto_update: bool = False
    impact_threshold: str = "MEDIUM"  # 이 수준 이상의 변경사항만 알림

class RealTimeRegulationMonitor:
    """실시간 규정 모니터링 시스템"""
    
    def __init__(self, regulation_db_path: str = "regulations.db"):
        self.regulation_db_path = regulation_db_path
        self.monitoring_config = MonitoringConfig()
        self.update_callbacks: List[Callable] = []
        self.is_monitoring = False
        self.monitor_thread = None
        
        # 외부 API 설정
        self.api_endpoints = {
            "FDA": {
                "base_url": "https://api.fda.gov",
                "endpoints": {
                    "food_enforcement": "/food/enforcement.json",
                    "food_recall": "/food/recall.json",
                    "food_guidance": "/food/guidance.json"
                },
                "headers": {"User-Agent": "KATI2-Compliance-System/1.0"}
            },
            "CBP": {
                "base_url": "https://api.cbp.gov",
                "endpoints": {
                    "regulations": "/regulations",
                    "notices": "/notices"
                },
                "headers": {"User-Agent": "KATI2-Compliance-System/1.0"}
            },
            "EU": {
                "base_url": "https://eur-lex.europa.eu",
                "endpoints": {
                    "food_safety": "/food-safety",
                    "regulations": "/regulations"
                },
                "headers": {"User-Agent": "KATI2-Compliance-System/1.0"}
            },
            "China": {
                "base_url": "https://www.customs.gov.cn",
                "endpoints": {
                    "regulations": "/regulations",
                    "announcements": "/announcements"
                },
                "headers": {"User-Agent": "KATI2-Compliance-System/1.0"}
            }
        }
        
        # 모니터링 이력 데이터베이스 초기화
        self._init_monitoring_db()
        
        logger.info("✅ RealTimeRegulationMonitor 초기화 완료")
    
    def _init_monitoring_db(self):
        """모니터링 데이터베이스 초기화"""
        try:
            conn = sqlite3.connect(self.regulation_db_path)
            cursor = conn.cursor()
            
            # 모니터링 이력 테이블
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS monitoring_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    regulation_id TEXT,
                    update_type TEXT,
                    old_value TEXT,
                    new_value TEXT,
                    source TEXT,
                    update_date TEXT,
                    impact_level TEXT,
                    affected_products TEXT,
                    description TEXT,
                    url TEXT,
                    processed BOOLEAN DEFAULT FALSE,
                    FOREIGN KEY (regulation_id) REFERENCES regulations (id)
                )
            ''')
            
            # 알림 설정 테이블
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS notification_settings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT,
                    notification_type TEXT,
                    enabled BOOLEAN DEFAULT TRUE,
                    impact_threshold TEXT DEFAULT 'MEDIUM',
                    created_date TEXT
                )
            ''')
            
            # 규정 변경 영향도 분석 테이블
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS impact_analysis (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    regulation_id TEXT,
                    product_category TEXT,
                    impact_score REAL,
                    risk_factors TEXT,
                    mitigation_measures TEXT,
                    analysis_date TEXT,
                    FOREIGN KEY (regulation_id) REFERENCES regulations (id)
                )
            ''')
            
            conn.commit()
            conn.close()
            logger.info("✅ 모니터링 데이터베이스 초기화 완료")
            
        except Exception as e:
            logger.error(f"❌ 모니터링 데이터베이스 초기화 실패: {e}")
    
    def start_monitoring(self):
        """모니터링 시작"""
        if self.is_monitoring:
            logger.warning("⚠️ 이미 모니터링이 실행 중입니다")
            return
        
        self.is_monitoring = True
        self.monitor_thread = threading.Thread(target=self._monitoring_loop, daemon=True)
        self.monitor_thread.start()
        logger.info("🚀 실시간 규정 모니터링 시작")
    
    def stop_monitoring(self):
        """모니터링 중지"""
        self.is_monitoring = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=5)
        logger.info("⏹️ 실시간 규정 모니터링 중지")
    
    def _monitoring_loop(self):
        """모니터링 루프"""
        while self.is_monitoring:
            try:
                # 모든 소스에서 업데이트 확인
                updates = self._check_all_sources()
                
                if updates:
                    logger.info(f"🔍 {len(updates)}개의 규정 업데이트 발견")
                    
                    # 업데이트 처리
                    for update in updates:
                        self._process_update(update)
                        
                        # 콜백 함수 호출
                        for callback in self.update_callbacks:
                            try:
                                callback(update)
                            except Exception as e:
                                logger.error(f"❌ 콜백 함수 실행 실패: {e}")
                
                # 설정된 간격만큼 대기
                time.sleep(self.monitoring_config.check_interval)
                
            except Exception as e:
                logger.error(f"❌ 모니터링 루프 오류: {e}")
                time.sleep(60)  # 오류 발생시 1분 대기
    
    def _check_all_sources(self) -> List[RegulationUpdate]:
        """모든 소스에서 업데이트 확인"""
        all_updates = []
        
        for source_name, source_config in self.api_endpoints.items():
            if source_name not in (self.monitoring_config.enabled_sources or []):
                continue
            
            try:
                source_updates = self._check_source(source_name, source_config)
                all_updates.extend(source_updates)
                logger.debug(f"✅ {source_name} 소스 확인 완료: {len(source_updates)}개 업데이트")
                
            except Exception as e:
                logger.warning(f"⚠️ {source_name} 소스 확인 실패: {e}")
        
        return all_updates
    
    def _check_source(self, source_name: str, source_config: Dict[str, Any]) -> List[RegulationUpdate]:
        """특정 소스에서 업데이트 확인"""
        updates = []
        
        try:
            if source_name == "FDA":
                updates.extend(self._check_fda_updates(source_config))
            elif source_name == "CBP":
                updates.extend(self._check_cbp_updates(source_config))
            elif source_name == "EU":
                updates.extend(self._check_eu_updates(source_config))
            elif source_name == "China":
                updates.extend(self._check_china_updates(source_config))
            
        except Exception as e:
            logger.error(f"❌ {source_name} 소스 확인 중 오류: {e}")
        
        return updates
    
    def _check_fda_updates(self, source_config: Dict[str, Any]) -> List[RegulationUpdate]:
        """FDA 업데이트 확인"""
        updates = []
        
        try:
            # FDA 식품 안전 관련 업데이트 확인
            for endpoint_name, endpoint_path in source_config["endpoints"].items():
                url = f"{source_config['base_url']}{endpoint_path}"
                params = {"limit": 5, "sort": "recall_initiation_date:desc"}
                
                response = requests.get(
                    url, 
                    params=params, 
                    headers=source_config["headers"],
                    timeout=30
                )
                
                if response.status_code == 200:
                    data = response.json()
                    
                    if "results" in data:
                        for item in data["results"]:
                            # 새로운 규정이나 변경사항 확인
                            update = self._parse_fda_item(item, endpoint_name)
                            if update:
                                updates.append(update)
                
                time.sleep(1)  # API 호출 간격 조절
                
        except Exception as e:
            logger.error(f"❌ FDA 업데이트 확인 실패: {e}")
        
        return updates
    
    def _check_cbp_updates(self, source_config: Dict[str, Any]) -> List[RegulationUpdate]:
        """CBP 업데이트 확인"""
        updates = []
        
        try:
            # CBP 규정 및 공지사항 확인
            for endpoint_name, endpoint_path in source_config["endpoints"].items():
                url = f"{source_config['base_url']}{endpoint_path}"
                
                response = requests.get(
                    url, 
                    headers=source_config["headers"],
                    timeout=30
                )
                
                if response.status_code == 200:
                    # CBP API 응답 파싱 (실제 구현에서는 응답 구조에 맞게 수정 필요)
                    pass
                
                time.sleep(1)
                
        except Exception as e:
            logger.error(f"❌ CBP 업데이트 확인 실패: {e}")
        
        return updates
    
    def _check_eu_updates(self, source_config: Dict[str, Any]) -> List[RegulationUpdate]:
        """EU 업데이트 확인"""
        updates = []
        
        try:
            # EU 식품 안전 및 규정 업데이트 확인
            for endpoint_name, endpoint_path in source_config["endpoints"].items():
                url = f"{source_config['base_url']}{endpoint_path}"
                
                response = requests.get(
                    url, 
                    headers=source_config["headers"],
                    timeout=30
                )
                
                if response.status_code == 200:
                    # EU API 응답 파싱 (실제 구현에서는 응답 구조에 맞게 수정 필요)
                    pass
                
                time.sleep(1)
                
        except Exception as e:
            logger.error(f"❌ EU 업데이트 확인 실패: {e}")
        
        return updates
    
    def _check_china_updates(self, source_config: Dict[str, Any]) -> List[RegulationUpdate]:
        """중국 업데이트 확인"""
        updates = []
        
        try:
            # 중국 해관 규정 및 공지사항 확인
            for endpoint_name, endpoint_path in source_config["endpoints"].items():
                url = f"{source_config['base_url']}{endpoint_path}"
                
                response = requests.get(
                    url, 
                    headers=source_config["headers"],
                    timeout=30
                )
                
                if response.status_code == 200:
                    # 중국 API 응답 파싱 (실제 구현에서는 응답 구조에 맞게 수정 필요)
                    pass
                
                time.sleep(1)
                
        except Exception as e:
            logger.error(f"❌ 중국 업데이트 확인 실패: {e}")
        
        return updates
    
    def _parse_fda_item(self, item: Dict[str, Any], endpoint_name: str) -> Optional[RegulationUpdate]:
        """FDA API 응답 항목 파싱"""
        try:
            # FDA 식품 안전 관련 항목 파싱
            if endpoint_name == "food_enforcement":
                return RegulationUpdate(
                    id=f"FDA_{item.get('recall_number', 'UNKNOWN')}",
                    regulation_id="US_FDA_FOOD_001",  # 기본 FDA 식품 규정 ID
                    update_type="ENFORCEMENT",
                    old_value=None,
                    new_value=json.dumps(item, ensure_ascii=False),
                    source="FDA",
                    update_date=item.get('recall_initiation_date', datetime.now().isoformat()),
                    impact_level=self._assess_fda_impact(item),
                    affected_products=item.get('product_description', '').split(', '),
                    description=f"FDA 식품 안전 집행 조치: {item.get('reason_for_recall', 'N/A')}",
                    url=item.get('url', None)
                )
            
            elif endpoint_name == "food_recall":
                return RegulationUpdate(
                    id=f"FDA_RECALL_{item.get('recall_number', 'UNKNOWN')}",
                    regulation_id="US_FDA_FOOD_001",
                    update_type="ENFORCEMENT",
                    old_value=None,
                    new_value=json.dumps(item, ensure_ascii=False),
                    source="FDA",
                    update_date=item.get('recall_date', datetime.now().isoformat()),
                    impact_level=self._assess_fda_impact(item),
                    affected_products=item.get('product_description', '').split(', '),
                    description=f"FDA 식품 리콜: {item.get('reason_for_recall', 'N/A')}",
                    url=item.get('url', None)
                )
            
        except Exception as e:
            logger.error(f"❌ FDA 항목 파싱 실패: {e}")
        
        return None
    
    def _assess_fda_impact(self, item: Dict[str, Any]) -> str:
        """FDA 항목의 영향도 평가"""
        try:
            # 리콜 분류에 따른 영향도 평가
            classification = item.get('classification', '').lower()
            
            if 'class i' in classification:
                return "CRITICAL"  # 심각한 건강 위험
            elif 'class ii' in classification:
                return "HIGH"      # 일시적인 건강 위험
            elif 'class iii' in classification:
                return "MEDIUM"    # 건강 위험 없음
            else:
                return "LOW"
                
        except:
            return "MEDIUM"
    
    def _process_update(self, update: RegulationUpdate):
        """업데이트 처리"""
        try:
            # 데이터베이스에 저장
            self._save_update_to_db(update)
            
            # 영향도 분석 수행
            impact_analysis = self._analyze_impact(update)
            if impact_analysis:
                self._save_impact_analysis(impact_analysis)
            
            # 알림 발송 (설정된 경우)
            if self.monitoring_config.notification_enabled:
                self._send_notification(update)
            
            # 자동 업데이트 (설정된 경우)
            if self.monitoring_config.auto_update:
                self._auto_update_regulation(update)
            
            logger.info(f"✅ 업데이트 처리 완료: {update.id}")
            
        except Exception as e:
            logger.error(f"❌ 업데이트 처리 실패: {e}")
    
    def _save_update_to_db(self, update: RegulationUpdate):
        """업데이트를 데이터베이스에 저장"""
        try:
            conn = sqlite3.connect(self.regulation_db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO monitoring_history 
                (regulation_id, update_type, old_value, new_value, source, update_date,
                 impact_level, affected_products, description, url, processed)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                update.regulation_id, update.update_type, update.old_value, update.new_value,
                update.source, update.update_date, update.impact_level,
                json.dumps(update.affected_products), update.description, update.url, False
            ))
            
            conn.commit()
            conn.close()
            
        except Exception as e:
            logger.error(f"❌ 업데이트 데이터베이스 저장 실패: {e}")
    
    def _analyze_impact(self, update: RegulationUpdate) -> Optional[Dict[str, Any]]:
        """규정 변경의 영향도 분석"""
        try:
            # 제품 카테고리별 영향도 분석
            impact_scores = {}
            risk_factors = []
            mitigation_measures = []
            
            for product in update.affected_products:
                # 제품별 영향도 점수 계산 (0-100)
                impact_score = self._calculate_product_impact(product, update)
                impact_scores[product] = impact_score
                
                # 리스크 요인 분석
                if impact_score > 70:
                    risk_factors.append(f"{product}: 높은 영향도 ({impact_score})")
                    mitigation_measures.append(f"{product}: 즉시 규정 준수성 검토 필요")
                elif impact_score > 40:
                    risk_factors.append(f"{product}: 중간 영향도 ({impact_score})")
                    mitigation_measures.append(f"{product}: 단계적 규정 준수성 개선")
                else:
                    risk_factors.append(f"{product}: 낮은 영향도 ({impact_score})")
                    mitigation_measures.append(f"{product}: 정기적인 모니터링")
            
            return {
                "regulation_id": update.regulation_id,
                "product_category": "식품",  # 기본값
                "impact_score": sum(impact_scores.values()) / len(impact_scores) if impact_scores else 0,
                "risk_factors": risk_factors,
                "mitigation_measures": mitigation_measures,
                "analysis_date": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"❌ 영향도 분석 실패: {e}")
            return None
    
    def _calculate_product_impact(self, product: str, update: RegulationUpdate) -> float:
        """제품별 영향도 점수 계산"""
        base_score = 50.0
        
        # 업데이트 타입에 따른 가중치
        type_multipliers = {
            "NEW": 1.2,           # 새로운 규정
            "MODIFIED": 1.0,      # 수정된 규정
            "DELETED": 0.8,       # 삭제된 규정
            "ENFORCEMENT": 1.5    # 집행 조치
        }
        
        # 영향도 레벨에 따른 가중치
        impact_multipliers = {
            "LOW": 0.5,
            "MEDIUM": 1.0,
            "HIGH": 1.5,
            "CRITICAL": 2.0
        }
        
        # 제품 관련성 점수
        product_relevance = 1.0
        if any(keyword in product.lower() for keyword in ["food", "식품", "라면", "noodle"]):
            product_relevance = 1.5
        
        # 최종 점수 계산
        final_score = base_score * \
                     type_multipliers.get(update.update_type, 1.0) * \
                     impact_multipliers.get(update.impact_level, 1.0) * \
                     product_relevance
        
        return min(100.0, max(0.0, final_score))
    
    def _save_impact_analysis(self, analysis: Dict[str, Any]):
        """영향도 분석 결과를 데이터베이스에 저장"""
        try:
            conn = sqlite3.connect(self.regulation_db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO impact_analysis 
                (regulation_id, product_category, impact_score, risk_factors, 
                 mitigation_measures, analysis_date)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (
                analysis["regulation_id"], analysis["product_category"], analysis["impact_score"],
                json.dumps(analysis["risk_factors"]), json.dumps(analysis["mitigation_measures"]),
                analysis["analysis_date"]
            ))
            
            conn.commit()
            conn.close()
            
        except Exception as e:
            logger.error(f"❌ 영향도 분석 저장 실패: {e}")
    
    def _send_notification(self, update: RegulationUpdate):
        """알림 발송"""
        try:
            # 설정된 임계값 이상의 변경사항만 알림
            impact_levels = {"LOW": 1, "MEDIUM": 2, "HIGH": 3, "CRITICAL": 4}
            threshold_level = impact_levels.get(self.monitoring_config.impact_threshold, 2)
            update_level = impact_levels.get(update.impact_level, 1)
            
            if update_level >= threshold_level:
                notification_message = self._create_notification_message(update)
                logger.info(f"🔔 알림 발송: {update.id}")
                logger.info(f"   {notification_message}")
                
                # 실제 구현에서는 이메일, SMS, 웹훅 등을 통해 알림 발송
                # self._send_email(notification_message)
                # self._send_sms(notification_message)
                # self._send_webhook(notification_message)
            
        except Exception as e:
            logger.error(f"❌ 알림 발송 실패: {e}")
    
    def _create_notification_message(self, update: RegulationUpdate) -> str:
        """알림 메시지 생성"""
        return f"""
🚨 규정 업데이트 알림

📋 업데이트 ID: {update.id}
🌍 소스: {update.source}
📅 날짜: {update.update_date}
⚠️ 영향도: {update.impact_level}
📝 설명: {update.description}

🔍 영향받는 제품: {', '.join(update.affected_products[:3])}

자세한 내용은 KATI2 시스템에서 확인하세요.
        """.strip()
    
    def _auto_update_regulation(self, update: RegulationUpdate):
        """규정 자동 업데이트"""
        try:
            # 실제 구현에서는 규정 데이터베이스 자동 업데이트
            logger.info(f"🔄 규정 자동 업데이트: {update.regulation_id}")
            
        except Exception as e:
            logger.error(f"❌ 규정 자동 업데이트 실패: {e}")
    
    def add_update_callback(self, callback: Callable[[RegulationUpdate], None]):
        """업데이트 콜백 함수 추가"""
        self.update_callbacks.append(callback)
        logger.info(f"✅ 업데이트 콜백 함수 추가됨: {callback.__name__}")
    
    def remove_update_callback(self, callback: Callable[[RegulationUpdate], None]):
        """업데이트 콜백 함수 제거"""
        if callback in self.update_callbacks:
            self.update_callbacks.remove(callback)
            logger.info(f"✅ 업데이트 콜백 함수 제거됨: {callback.__name__}")
    
    def get_recent_updates(self, limit: int = 10) -> List[RegulationUpdate]:
        """최근 업데이트 조회"""
        try:
            conn = sqlite3.connect(self.regulation_db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT * FROM monitoring_history 
                ORDER BY update_date DESC 
                LIMIT ?
            ''', (limit,))
            
            rows = cursor.fetchall()
            conn.close()
            
            updates = []
            for row in rows:
                update = RegulationUpdate(
                    id=str(row[0]),
                    regulation_id=row[1],
                    update_type=row[2],
                    old_value=row[3],
                    new_value=row[4],
                    source=row[5],
                    update_date=row[6],
                    impact_level=row[7],
                    affected_products=json.loads(row[8]) if row[8] else [],
                    description=row[9],
                    url=row[10]
                )
                updates.append(update)
            
            return updates
            
        except Exception as e:
            logger.error(f"❌ 최근 업데이트 조회 실패: {e}")
            return []
    
    def get_impact_analysis(self, regulation_id: str) -> List[Dict[str, Any]]:
        """특정 규정의 영향도 분석 결과 조회"""
        try:
            conn = sqlite3.connect(self.regulation_db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT * FROM impact_analysis 
                WHERE regulation_id = ?
                ORDER BY analysis_date DESC
            ''', (regulation_id,))
            
            rows = cursor.fetchall()
            conn.close()
            
            analyses = []
            for row in rows:
                analysis = {
                    "id": row[0],
                    "regulation_id": row[1],
                    "product_category": row[2],
                    "impact_score": row[3],
                    "risk_factors": json.loads(row[4]) if row[4] else [],
                    "mitigation_measures": json.loads(row[5]) if row[5] else [],
                    "analysis_date": row[6]
                }
                analyses.append(analysis)
            
            return analyses
            
        except Exception as e:
            logger.error(f"❌ 영향도 분석 조회 실패: {e}")
            return []

# 사용 예시
if __name__ == "__main__":
    # 모니터링 시스템 초기화
    monitor = RealTimeRegulationMonitor()
    
    # 업데이트 콜백 함수 정의
    def update_notification(update: RegulationUpdate):
        print(f"🔔 새로운 규정 업데이트: {update.description}")
        print(f"   영향도: {update.impact_level}")
        print(f"   영향받는 제품: {', '.join(update.affected_products)}")
        print("-" * 50)
    
    # 콜백 함수 등록
    monitor.add_update_callback(update_notification)
    
    # 모니터링 설정
    monitor.monitoring_config.check_interval = 1800  # 30분
    monitor.monitoring_config.enabled_sources = ["FDA", "CBP"]
    monitor.monitoring_config.impact_threshold = "MEDIUM"
    
    # 모니터링 시작
    print("🚀 실시간 규정 모니터링 시작...")
    monitor.start_monitoring()
    
    try:
        # 5분간 모니터링 실행
        time.sleep(300)
    except KeyboardInterrupt:
        print("\n⏹️ 모니터링 중지 요청됨")
    finally:
        monitor.stop_monitoring()
        print("✅ 모니터링 종료")
    
    # 최근 업데이트 확인
    print("\n📋 최근 업데이트:")
    recent_updates = monitor.get_recent_updates(5)
    for update in recent_updates:
        print(f"  - {update.source}: {update.description[:50]}...")
    
    # 영향도 분석 결과 확인
    print("\n📊 영향도 분석:")
    impact_analyses = monitor.get_impact_analysis("US_FDA_FOOD_001")
    for analysis in impact_analyses:
        print(f"  - 제품 카테고리: {analysis['product_category']}")
        print(f"    영향도 점수: {analysis['impact_score']:.1f}/100")
        print(f"    리스크 요인: {len(analysis['risk_factors'])}개")
