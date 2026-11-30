"""
데이터베이스 모델 정의
"""
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

# 전역 db 인스턴스
db = SQLAlchemy()

class Projects(db.Model):
    __tablename__ = 'projects'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text)
    target_country = db.Column(db.String(100))
    product_name = db.Column(db.String(255))
    expected_date = db.Column(db.String(50))
    priority = db.Column(db.String(50), default='보통')
    status = db.Column(db.String(50), default='진행중')
    progress = db.Column(db.Integer, default=10)
    auto_progress_enabled = db.Column(db.Boolean, default=True)  # 자동 진행률 계산 사용 여부
    checklist_data = db.Column(db.Text)  # JSON 형태로 체크리스트 데이터 저장
    progress_history = db.Column(db.Text)  # JSON 형태로 진행률 히스토리 저장
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_updated = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        import json
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'target_country': self.target_country,
            'product_name': self.product_name,
            'expected_date': self.expected_date,
            'priority': self.priority,
            'status': self.status,
            'progress': self.progress,
            'auto_progress_enabled': self.auto_progress_enabled,
            'checklist_data': json.loads(self.checklist_data) if self.checklist_data else {},
            'progress_history': json.loads(self.progress_history) if self.progress_history else [],
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'last_updated': self.last_updated.isoformat() if self.last_updated else None
        }


class ProjectChecklist(db.Model):
    """프로젝트 체크리스트 상세 테이블"""
    __tablename__ = 'project_checklist'
    
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    category_id = db.Column(db.String(100), nullable=False)  # 규제_분석, 라벨_준수 등
    task_id = db.Column(db.String(100), nullable=False)      # country_research, label_upload 등
    task_name = db.Column(db.String(255), nullable=False)
    is_completed = db.Column(db.Boolean, default=False)
    completed_at = db.Column(db.DateTime)
    weight = db.Column(db.Float, default=0.0)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 복합 유니크 제약조건
    __table_args__ = (db.UniqueConstraint('project_id', 'category_id', 'task_id'),)
    
    def to_dict(self):
        return {
            'id': self.id,
            'project_id': self.project_id,
            'category_id': self.category_id,
            'task_id': self.task_id,
            'task_name': self.task_name,
            'is_completed': self.is_completed,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'weight': self.weight,
            'notes': self.notes,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }


class ProjectProgressHistory(db.Model):
    """프로젝트 진행률 히스토리 테이블"""
    __tablename__ = 'project_progress_history'
    
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    progress_value = db.Column(db.Integer, nullable=False)
    calculation_method = db.Column(db.String(50), default='manual')  # manual, auto, hybrid
    checklist_progress = db.Column(db.Float)
    time_weight = db.Column(db.Float)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'project_id': self.project_id,
            'progress_value': self.progress_value,
            'calculation_method': self.calculation_method,
            'checklist_progress': self.checklist_progress,
            'time_weight': self.time_weight,
            'notes': self.notes,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }