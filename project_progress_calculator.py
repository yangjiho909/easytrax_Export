#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
📊 프로젝트 진행률 자동 계산 시스템
- 단계별 체크리스트 기반 계산
- 시간 기반 가중치 적용
- 작업 완료도 추적
"""

import os
import sys
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import json
import logging

# 상위 디렉토리에서 모듈 import
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models import db, Projects, ProjectChecklist, ProjectProgressHistory

# 로거 설정
logger = logging.getLogger(__name__)

class ProjectProgressCalculator:
    """프로젝트 진행률 자동 계산기"""
    
    def __init__(self):
        self.default_checklist = {
            "규제_분석": {
                "name": "수출 규정 분석",
                "weight": 25,
                "sub_tasks": [
                    {"id": "country_research", "name": "대상국 규제 조사", "weight": 40},
                    {"id": "product_classification", "name": "제품 분류 확인", "weight": 30},
                    {"id": "regulation_analysis", "name": "규제 요구사항 분석", "weight": 30}
                ]
            },
            "라벨_준수": {
                "name": "라벨 규정 준수 검사",
                "weight": 25,
                "sub_tasks": [
                    {"id": "label_upload", "name": "라벨 이미지 업로드", "weight": 20},
                    {"id": "ocr_analysis", "name": "OCR 분석 완료", "weight": 30},
                    {"id": "compliance_check", "name": "규정 준수 검사", "weight": 35},
                    {"id": "issue_resolution", "name": "문제점 해결", "weight": 15}
                ]
            },
            "문서_생성": {
                "name": "수출 문서 생성",
                "weight": 25,
                "sub_tasks": [
                    {"id": "template_selection", "name": "템플릿 선택", "weight": 20},
                    {"id": "data_input", "name": "데이터 입력", "weight": 40},
                    {"id": "document_generation", "name": "문서 생성", "weight": 25},
                    {"id": "review_approval", "name": "검토 및 승인", "weight": 15}
                ]
            },
            "최종_검토": {
                "name": "최종 검토 및 완료",
                "weight": 25,
                "sub_tasks": [
                    {"id": "final_review", "name": "최종 검토", "weight": 50},
                    {"id": "quality_check", "name": "품질 확인", "weight": 30},
                    {"id": "completion", "name": "프로젝트 완료", "weight": 20}
                ]
            }
        }
    
    def calculate_progress(self, project_id: int, checklist_data: Optional[Dict] = None) -> Dict:
        """
        프로젝트 진행률 자동 계산
        
        Args:
            project_id: 프로젝트 ID
            checklist_data: 체크리스트 완료 데이터
            
        Returns:
            Dict: 계산된 진행률 정보
        """
        try:
            project = Projects.query.get(project_id)
            if not project:
                return {"success": False, "message": "프로젝트를 찾을 수 없습니다."}
            
            # 1. 체크리스트 기반 진행률 계산
            checklist_progress = self._calculate_checklist_progress(checklist_data)
            
            # 2. 시간 기반 가중치 계산
            time_weight = self._calculate_time_weight(project)
            
            # 3. 최종 진행률 계산 (체크리스트 70% + 시간 가중치 30%)
            final_progress = (checklist_progress * 0.7) + (time_weight * 0.3)
            final_progress = max(0, min(100, round(final_progress)))
            
            # 4. 진행률 히스토리 업데이트
            progress_history = self._update_progress_history(project, final_progress, checklist_progress, time_weight)
            
            return {
                "success": True,
                "progress": final_progress,
                "checklist_progress": checklist_progress,
                "time_weight": time_weight,
                "calculation_method": "체크리스트(70%) + 시간가중치(30%)",
                "updated_at": datetime.now().isoformat(),
                "progress_history": progress_history
            }
            
        except Exception as e:
            logger.error(f"진행률 계산 실패: {e}")
            return {"success": False, "message": f"진행률 계산 중 오류가 발생했습니다: {str(e)}"}
    
    def _calculate_checklist_progress(self, checklist_data: Optional[Dict]) -> float:
        """체크리스트 기반 진행률 계산"""
        if not checklist_data:
            return 10.0  # 기본값
        
        total_weight = 0
        completed_weight = 0
        
        for category_id, category in self.default_checklist.items():
            category_weight = category["weight"]
            total_weight += category_weight
            
            # 카테고리별 완료도 계산
            category_completion = 0
            if category_id in checklist_data:
                category_data = checklist_data[category_id]
                sub_total_weight = 0
                sub_completed_weight = 0
                
                for sub_task in category["sub_tasks"]:
                    sub_task_weight = sub_task["weight"]
                    sub_total_weight += sub_task_weight
                    
                    if category_data.get(sub_task["id"], False):
                        sub_completed_weight += sub_task_weight
                
                if sub_total_weight > 0:
                    category_completion = (sub_completed_weight / sub_total_weight) * 100
            
            completed_weight += (category_completion / 100) * category_weight
        
        if total_weight > 0:
            return (completed_weight / total_weight) * 100
        else:
            return 0.0
    
    def _calculate_time_weight(self, project: Projects) -> float:
        """시간 기반 가중치 계산"""
        try:
            if not project.expected_date:
                return 50.0  # 예상 완료일이 없으면 중간값
            
            # 예상 완료일 파싱
            try:
                expected_date = datetime.strptime(project.expected_date, '%Y-%m-%d')
            except ValueError:
                try:
                    expected_date = datetime.strptime(project.expected_date, '%Y-%m-%d %H:%M:%S')
                except ValueError:
                    return 50.0
            
            current_date = datetime.now()
            start_date = project.created_at
            
            # 전체 프로젝트 기간
            total_duration = (expected_date - start_date).total_seconds()
            if total_duration <= 0:
                return 100.0  # 예상 완료일이 이미 지났으면 100%
            
            # 경과 시간
            elapsed_time = (current_date - start_date).total_seconds()
            
            # 시간 기반 진행률 계산
            time_progress = (elapsed_time / total_duration) * 100
            
            # 100%를 넘지 않도록 제한
            return min(100.0, max(0.0, time_progress))
            
        except Exception as e:
            logger.error(f"시간 가중치 계산 실패: {e}")
            return 50.0
    
    def _update_progress_history(self, project: Projects, new_progress: int, checklist_progress: float = None, time_weight: float = None) -> List[Dict]:
        """진행률 히스토리 업데이트"""
        try:
            # 새로운 히스토리 항목 생성
            history_item = ProjectProgressHistory(
                project_id=project.id,
                progress_value=new_progress,
                calculation_method='auto',
                checklist_progress=checklist_progress,
                time_weight=time_weight,
                notes=f"자동 계산: 체크리스트({checklist_progress:.1f}%) + 시간가중치({time_weight:.1f}%)"
            )
            
            db.session.add(history_item)
            db.session.commit()
            
            # 최근 10개 히스토리 반환
            recent_history = ProjectProgressHistory.query.filter_by(
                project_id=project.id
            ).order_by(ProjectProgressHistory.created_at.desc()).limit(10).all()
            
            return [item.to_dict() for item in recent_history]
            
        except Exception as e:
            logger.error(f"진행률 히스토리 업데이트 실패: {e}")
            db.session.rollback()
            return []
    
    def get_checklist_template(self, project_type: str = "default") -> Dict:
        """프로젝트 타입별 체크리스트 템플릿 반환"""
        return {
            "template": self.default_checklist,
            "total_weight": sum(category["weight"] for category in self.default_checklist.values()),
            "categories": len(self.default_checklist),
            "sub_tasks_count": sum(len(category["sub_tasks"]) for category in self.default_checklist.values())
        }
    
    def update_checklist_item(self, project_id: int, category_id: str, task_id: str, completed: bool) -> Dict:
        """체크리스트 항목 업데이트 및 진행률 재계산"""
        try:
            # 현재 체크리스트 데이터 로드 (실제 구현에서는 DB에서 가져옴)
            checklist_data = self._load_checklist_data(project_id)
            
            # 체크리스트 항목 업데이트
            if category_id not in checklist_data:
                checklist_data[category_id] = {}
            
            checklist_data[category_id][task_id] = completed
            
            # 체크리스트 데이터 저장
            self._save_checklist_data(project_id, checklist_data)
            
            # 진행률 재계산
            progress_result = self.calculate_progress(project_id, checklist_data)
            
            if progress_result["success"]:
                # 프로젝트 진행률 업데이트
                project = Projects.query.get(project_id)
                if project:
                    project.progress = progress_result["progress"]
                    project.last_updated = datetime.utcnow()
                    db.session.commit()
            
            return progress_result
            
        except Exception as e:
            logger.error(f"체크리스트 업데이트 실패: {e}")
            return {"success": False, "message": f"체크리스트 업데이트 중 오류가 발생했습니다: {str(e)}"}
    
    def _load_checklist_data(self, project_id: int) -> Dict:
        """체크리스트 데이터 로드"""
        try:
            checklist_items = ProjectChecklist.query.filter_by(project_id=project_id).all()
            checklist_data = {}
            
            for item in checklist_items:
                if item.category_id not in checklist_data:
                    checklist_data[item.category_id] = {}
                checklist_data[item.category_id][item.task_id] = item.is_completed
            
            return checklist_data
            
        except Exception as e:
            logger.error(f"체크리스트 데이터 로드 실패: {e}")
            return {}
    
    def _save_checklist_data(self, project_id: int, checklist_data: Dict):
        """체크리스트 데이터 저장"""
        try:
            # 기존 체크리스트 항목들 가져오기
            existing_items = {
                (item.category_id, item.task_id): item
                for item in ProjectChecklist.query.filter_by(project_id=project_id).all()
            }
            
            # 체크리스트 데이터 업데이트
            for category_id, tasks in checklist_data.items():
                for task_id, is_completed in tasks.items():
                    key = (category_id, task_id)
                    
                    if key in existing_items:
                        # 기존 항목 업데이트
                        item = existing_items[key]
                        if item.is_completed != is_completed:
                            item.is_completed = is_completed
                            item.completed_at = datetime.now() if is_completed else None
                            item.updated_at = datetime.now()
                    else:
                        # 새 항목 생성
                        task_name = self._get_task_name(category_id, task_id)
                        weight = self._get_task_weight(category_id, task_id)
                        
                        new_item = ProjectChecklist(
                            project_id=project_id,
                            category_id=category_id,
                            task_id=task_id,
                            task_name=task_name,
                            is_completed=is_completed,
                            completed_at=datetime.now() if is_completed else None,
                            weight=weight
                        )
                        db.session.add(new_item)
            
            db.session.commit()
            
        except Exception as e:
            logger.error(f"체크리스트 데이터 저장 실패: {e}")
            db.session.rollback()
            raise
    
    def _get_task_name(self, category_id: str, task_id: str) -> str:
        """카테고리와 작업 ID로 작업 이름 가져오기"""
        try:
            category = self.default_checklist.get(category_id, {})
            for task in category.get("sub_tasks", []):
                if task["id"] == task_id:
                    return task["name"]
            return task_id  # 기본값
        except:
            return task_id
    
    def _get_task_weight(self, category_id: str, task_id: str) -> float:
        """카테고리와 작업 ID로 가중치 가져오기"""
        try:
            category = self.default_checklist.get(category_id, {})
            for task in category.get("sub_tasks", []):
                if task["id"] == task_id:
                    return float(task["weight"])
            return 0.0  # 기본값
        except:
            return 0.0
    
    def get_progress_analytics(self, project_id: int) -> Dict:
        """프로젝트 진행률 분석 정보"""
        try:
            project = Projects.query.get(project_id)
            if not project:
                return {"success": False, "message": "프로젝트를 찾을 수 없습니다."}
            
            # 현재 진행률 계산
            progress_result = self.calculate_progress(project_id)
            
            if not progress_result["success"]:
                return progress_result
            
            # 분석 정보 생성
            analytics = {
                "current_progress": progress_result["progress"],
                "calculation_breakdown": {
                    "checklist_contribution": f"{progress_result['checklist_progress']:.1f}% (가중치 70%)",
                    "time_contribution": f"{progress_result['time_weight']:.1f}% (가중치 30%)"
                },
                "project_info": {
                    "created": project.created_at.isoformat() if project.created_at else None,
                    "expected_completion": project.expected_date,
                    "current_status": project.status,
                    "days_elapsed": (datetime.now() - project.created_at).days if project.created_at else 0
                },
                "recommendations": self._generate_recommendations(project, progress_result)
            }
            
            return {"success": True, "analytics": analytics}
            
        except Exception as e:
            logger.error(f"진행률 분석 실패: {e}")
            return {"success": False, "message": f"진행률 분석 중 오류가 발생했습니다: {str(e)}"}
    
    def _generate_recommendations(self, project: Projects, progress_result: Dict) -> List[str]:
        """프로젝트 진행률 기반 추천사항 생성"""
        recommendations = []
        progress = progress_result["progress"]
        
        if progress < 25:
            recommendations.append("🚀 프로젝트 초기 단계입니다. 수출 규정 분석부터 시작하세요.")
            recommendations.append("📋 체크리스트를 활용하여 단계별로 진행하세요.")
        elif progress < 50:
            recommendations.append("📊 진행률이 양호합니다. 라벨 규정 준수 검사를 진행하세요.")
            recommendations.append("🔍 중간 점검을 통해 누락된 항목이 없는지 확인하세요.")
        elif progress < 75:
            recommendations.append("📝 문서 생성 단계입니다. 수출 서류 준비를 시작하세요.")
            recommendations.append("⚡ 진행률이 좋습니다. 마무리 작업에 집중하세요.")
        else:
            recommendations.append("🎉 프로젝트가 거의 완료되었습니다. 최종 검토를 진행하세요.")
            recommendations.append("✅ 모든 항목을 재점검하고 품질 확인을 완료하세요.")
        
        # 시간 기반 추천
        if project.expected_date:
            try:
                expected_date = datetime.strptime(project.expected_date, '%Y-%m-%d')
                days_remaining = (expected_date - datetime.now()).days
                
                if days_remaining < 0:
                    recommendations.append("⚠️ 예상 완료일이 지났습니다. 일정 조정을 고려하세요.")
                elif days_remaining < 7:
                    recommendations.append("⏰ 완료일이 임박했습니다. 우선순위 작업에 집중하세요.")
            except ValueError:
                pass
        
        return recommendations


def main():
    """진행률 계산기 테스트"""
    print("📊 프로젝트 진행률 자동 계산 시스템 테스트")
    print("=" * 60)
    
    calculator = ProjectProgressCalculator()
    
    # 1. 체크리스트 템플릿 표시
    template = calculator.get_checklist_template()
    print("📋 기본 체크리스트 템플릿:")
    print(f"   총 카테고리: {template['categories']}개")
    print(f"   총 세부 작업: {template['sub_tasks_count']}개")
    print(f"   총 가중치: {template['total_weight']}%")
    
    # 2. 샘플 체크리스트 데이터로 진행률 계산 테스트
    sample_checklist = {
        "규제_분석": {
            "country_research": True,
            "product_classification": True,
            "regulation_analysis": False
        },
        "라벨_준수": {
            "label_upload": True,
            "ocr_analysis": False,
            "compliance_check": False,
            "issue_resolution": False
        }
    }
    
    print(f"\n🧮 샘플 데이터로 진행률 계산:")
    checklist_progress = calculator._calculate_checklist_progress(sample_checklist)
    print(f"   체크리스트 기반 진행률: {checklist_progress:.1f}%")
    
    # 3. 추천사항 예시
    print(f"\n💡 진행률별 추천사항 예시:")
    for progress_level in [20, 45, 70, 90]:
        sample_result = {"progress": progress_level}
        recommendations = calculator._generate_recommendations(None, sample_result)
        print(f"\n   {progress_level}% 진행률:")
        for rec in recommendations[:2]:  # 처음 2개만 표시
            print(f"     • {rec}")


if __name__ == "__main__":
    main()
