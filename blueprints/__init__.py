# Blueprint 패키지 초기화 파일
from .hs_classification import hs_bp
from .compliance_analysis import compliance_bp
from .ai_assistant import ai_bp
from .document_generation import document_bp
from .label_generation import label_bp
from .customs_rejection import customs_bp
from .project_management import project_bp
from .system_status import system_bp

# 모든 Blueprint들을 등록하는 함수
def register_blueprints(app):
    """모든 Blueprint를 Flask 앱에 등록"""
    app.register_blueprint(hs_bp)
    app.register_blueprint(compliance_bp)
    app.register_blueprint(ai_bp)
    app.register_blueprint(document_bp)
    app.register_blueprint(label_bp)
    app.register_blueprint(customs_bp)
    app.register_blueprint(project_bp)
    app.register_blueprint(system_bp)
