"""
프로젝트 관리 관련 Blueprint
"""
from flask import Blueprint, render_template, request, jsonify
import os
import sys
import json
import logging
from datetime import datetime

# 상위 디렉토리에서 모듈 import
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models import db, Projects, ProjectChecklist, ProjectProgressHistory
from project_progress_calculator import ProjectProgressCalculator

# Blueprint 생성
project_bp = Blueprint('project_management', __name__, url_prefix='')

# 로거 설정
logger = logging.getLogger(__name__)

# 진행률 계산기 인스턴스
progress_calculator = ProjectProgressCalculator()

@project_bp.route('/project-management')
def project_management():
    """프로젝트 관리 메인 페이지"""
    return render_template('pages/project_management.html')

@project_bp.route('/project-overview')
def project_overview():
    """프로젝트 개요 페이지"""
    return render_template('pages/project_overview.html')

@project_bp.route('/project-checklist')
def project_checklist():
    """프로젝트 체크리스트 페이지"""
    return render_template('pages/project_checklist.html')

@project_bp.route('/api/projects', methods=['GET'])
def api_projects_list():
    """프로젝트 목록 조회 API"""
    try:
        projects = Projects.query.order_by(Projects.created_at.desc()).all()
        projects_data = [project.to_dict() for project in projects]
        
        return jsonify({
            'success': True,
            'projects': projects_data,
            'total_count': len(projects_data)
        })
        
    except Exception as e:
        logger.error(f"프로젝트 목록 조회 실패: {e}")
        return jsonify({
            'success': False,
            'message': f'프로젝트 목록 조회 중 오류가 발생했습니다: {str(e)}'
        })

@project_bp.route('/api/projects', methods=['POST'])
def api_projects_create():
    """프로젝트 생성 API"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': '프로젝트 데이터가 없습니다.'})
        
        # 필수 필드 검증
        name = data.get('name', '').strip()
        if not name:
            return jsonify({'success': False, 'message': '프로젝트명을 입력해주세요.'})
        
        # 새 프로젝트 생성
        new_project = Projects(
            name=name,
            description=data.get('description', ''),
            target_country=data.get('target_country', ''),
            product_name=data.get('product_name', ''),
            expected_date=data.get('expected_date', ''),
            priority=data.get('priority', '보통'),
            status=data.get('status', '진행중'),
            progress=data.get('progress', 10)
        )
        
        db.session.add(new_project)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'project': new_project.to_dict(),
            'message': '프로젝트가 성공적으로 생성되었습니다.'
        })
        
    except Exception as e:
        logger.error(f"프로젝트 생성 실패: {e}")
        db.session.rollback()
        return jsonify({
            'success': False,
            'message': f'프로젝트 생성 중 오류가 발생했습니다: {str(e)}'
        })

@project_bp.route('/api/projects/<int:project_id>', methods=['PUT'])
def api_projects_update(project_id):
    """프로젝트 수정 API"""
    try:
        project = Projects.query.get(project_id)
        if not project:
            return jsonify({'success': False, 'message': '프로젝트를 찾을 수 없습니다.'})
        
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': '수정할 데이터가 없습니다.'})
        
        # 프로젝트 정보 업데이트
        if 'name' in data:
            project.name = data['name'].strip()
        if 'description' in data:
            project.description = data['description']
        if 'target_country' in data:
            project.target_country = data['target_country']
        if 'product_name' in data:
            project.product_name = data['product_name']
        if 'expected_date' in data:
            project.expected_date = data['expected_date']
        if 'priority' in data:
            project.priority = data['priority']
        if 'status' in data:
            project.status = data['status']
        if 'progress' in data:
            project.progress = data['progress']
        
        project.last_updated = datetime.utcnow()
        db.session.commit()
        
        return jsonify({
            'success': True,
            'project': project.to_dict(),
            'message': '프로젝트가 성공적으로 수정되었습니다.'
        })
        
    except Exception as e:
        logger.error(f"프로젝트 수정 실패: {e}")
        db.session.rollback()
        return jsonify({
            'success': False,
            'message': f'프로젝트 수정 중 오류가 발생했습니다: {str(e)}'
        })

@project_bp.route('/api/projects/<int:project_id>', methods=['DELETE'])
def api_projects_delete(project_id):
    """프로젝트 삭제 API"""
    try:
        project = Projects.query.get(project_id)
        if not project:
            return jsonify({'success': False, 'message': '프로젝트를 찾을 수 없습니다.'})
        
        db.session.delete(project)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '프로젝트가 성공적으로 삭제되었습니다.'
        })
        
    except Exception as e:
        logger.error(f"프로젝트 삭제 실패: {e}")
        db.session.rollback()
        return jsonify({
            'success': False,
            'message': f'프로젝트 삭제 중 오류가 발생했습니다: {str(e)}'
        })

@project_bp.route('/api/projects/<int:project_id>/progress/auto-calculate', methods=['POST'])
def api_auto_calculate_progress(project_id):
    """프로젝트 진행률 자동 계산 API"""
    try:
        data = request.get_json() or {}
        checklist_data = data.get('checklist_data')
        
        # 진행률 자동 계산
        result = progress_calculator.calculate_progress(project_id, checklist_data)
        
        if result["success"]:
            # 프로젝트 진행률 업데이트
            project = Projects.query.get(project_id)
            if project and project.auto_progress_enabled:
                project.progress = result["progress"]
                project.last_updated = datetime.utcnow()
                db.session.commit()
                
                return jsonify({
                    'success': True,
                    'message': '진행률이 자동으로 계산되었습니다.',
                    'result': result
                })
            else:
                return jsonify({
                    'success': False,
                    'message': '자동 진행률 계산이 비활성화되어 있습니다.'
                })
        else:
            return jsonify(result)
            
    except Exception as e:
        logger.error(f"자동 진행률 계산 실패: {e}")
        return jsonify({
            'success': False,
            'message': f'진행률 계산 중 오류가 발생했습니다: {str(e)}'
        })

@project_bp.route('/api/projects/<int:project_id>/checklist', methods=['GET'])
def api_get_project_checklist(project_id):
    """프로젝트 체크리스트 조회 API"""
    try:
        # 체크리스트 템플릿 가져오기
        template = progress_calculator.get_checklist_template()
        
        # 현재 체크리스트 상태 가져오기
        checklist_items = ProjectChecklist.query.filter_by(project_id=project_id).all()
        current_state = {}
        
        for item in checklist_items:
            if item.category_id not in current_state:
                current_state[item.category_id] = {}
            current_state[item.category_id][item.task_id] = {
                'completed': item.is_completed,
                'completed_at': item.completed_at.isoformat() if item.completed_at else None,
                'notes': item.notes
            }
        
        return jsonify({
            'success': True,
            'template': template,
            'current_state': current_state
        })
        
    except Exception as e:
        logger.error(f"체크리스트 조회 실패: {e}")
        return jsonify({
            'success': False,
            'message': f'체크리스트 조회 중 오류가 발생했습니다: {str(e)}'
        })

@project_bp.route('/api/projects/<int:project_id>/checklist/update', methods=['POST'])
def api_update_checklist_item(project_id):
    """체크리스트 항목 업데이트 API"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': '업데이트할 데이터가 없습니다.'})
        
        category_id = data.get('category_id')
        task_id = data.get('task_id')
        completed = data.get('completed', False)
        notes = data.get('notes', '')
        
        if not category_id or not task_id:
            return jsonify({
                'success': False,
                'message': 'category_id와 task_id는 필수입니다.'
            })
        
        # 체크리스트 항목 업데이트 및 진행률 재계산
        result = progress_calculator.update_checklist_item(
            project_id, category_id, task_id, completed
        )
        
        # 노트 업데이트
        if notes:
            checklist_item = ProjectChecklist.query.filter_by(
                project_id=project_id,
                category_id=category_id,
                task_id=task_id
            ).first()
            
            if checklist_item:
                checklist_item.notes = notes
                db.session.commit()
        
        if result["success"]:
            return jsonify({
                'success': True,
                'message': '체크리스트가 업데이트되었습니다.',
                'new_progress': result.get('progress'),
                'calculation_details': result
            })
        else:
            return jsonify(result)
            
    except Exception as e:
        logger.error(f"체크리스트 업데이트 실패: {e}")
        db.session.rollback()
        return jsonify({
            'success': False,
            'message': f'체크리스트 업데이트 중 오류가 발생했습니다: {str(e)}'
        })

@project_bp.route('/api/projects/<int:project_id>/progress/analytics', methods=['GET'])
def api_get_progress_analytics(project_id):
    """프로젝트 진행률 분석 정보 API"""
    try:
        analytics = progress_calculator.get_progress_analytics(project_id)
        return jsonify(analytics)
        
    except Exception as e:
        logger.error(f"진행률 분석 실패: {e}")
        return jsonify({
            'success': False,
            'message': f'진행률 분석 중 오류가 발생했습니다: {str(e)}'
        })

@project_bp.route('/api/projects/<int:project_id>/progress/history', methods=['GET'])
def api_get_progress_history(project_id):
    """프로젝트 진행률 히스토리 조회 API"""
    try:
        history_items = ProjectProgressHistory.query.filter_by(
            project_id=project_id
        ).order_by(ProjectProgressHistory.created_at.desc()).limit(20).all()
        
        history = [item.to_dict() for item in history_items]
        
        return jsonify({
            'success': True,
            'history': history,
            'total_count': len(history)
        })
        
    except Exception as e:
        logger.error(f"진행률 히스토리 조회 실패: {e}")
        return jsonify({
            'success': False,
            'message': f'진행률 히스토리 조회 중 오류가 발생했습니다: {str(e)}'
        })

@project_bp.route('/api/projects/<int:project_id>/auto-progress/toggle', methods=['POST'])
def api_toggle_auto_progress(project_id):
    """자동 진행률 계산 활성화/비활성화 API"""
    try:
        data = request.get_json() or {}
        enabled = data.get('enabled', True)
        
        project = Projects.query.get(project_id)
        if not project:
            return jsonify({'success': False, 'message': '프로젝트를 찾을 수 없습니다.'})
        
        project.auto_progress_enabled = enabled
        project.last_updated = datetime.utcnow()
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'자동 진행률 계산이 {"활성화" if enabled else "비활성화"}되었습니다.',
            'auto_progress_enabled': enabled
        })
        
    except Exception as e:
        logger.error(f"자동 진행률 설정 변경 실패: {e}")
        db.session.rollback()
        return jsonify({
            'success': False,
            'message': f'설정 변경 중 오류가 발생했습니다: {str(e)}'
        })

# Blueprint 초기화 함수
def init_project_blueprint():
    """Blueprint 초기화"""
    pass  # 데이터베이스 모델만 사용하므로 별도 초기화 불필요
