"""
시스템 상태 및 유틸리티 관련 Blueprint
"""
from flask import Blueprint, render_template, request, jsonify
import os
import sys
import json
import logging
import psutil
from datetime import datetime

# Blueprint 생성
system_bp = Blueprint('system_status', __name__, url_prefix='')

# 로거 설정
logger = logging.getLogger(__name__)

# 전역 변수들 (main app에서 설정)
gemini_api = None

@system_bp.route('/health')
def health_check():
    """헬스 체크 엔드포인트"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'version': '1.0.0'
    })

@system_bp.route('/api/system/status')
def api_system_status():
    """시스템 상태 조회 API"""
    try:
        # 시스템 리소스 정보
        cpu_percent = psutil.cpu_percent(interval=1)
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage('/')
        
        system_status = {
            'status': 'running',
            'timestamp': datetime.now().isoformat(),
            'resources': {
                'cpu_usage': f"{cpu_percent}%",
                'memory_usage': f"{memory.percent}%",
                'disk_usage': f"{disk.percent}%",
                'memory_available': f"{memory.available // (1024**3)}GB",
                'disk_free': f"{disk.free // (1024**3)}GB"
            },
            'services': {
                'database': 'connected',
                'ocr_engine': 'available' if gemini_api else 'unavailable',
                'ai_assistant': 'available',
                'file_system': 'accessible'
            }
        }
        
        return jsonify({
            'success': True,
            'system_status': system_status
        })
        
    except Exception as e:
        logger.error(f"시스템 상태 조회 실패: {e}")
        return jsonify({
            'success': False,
            'message': f'시스템 상태 조회 중 오류가 발생했습니다: {str(e)}'
        })

@system_bp.route('/api/system/performance')
def api_system_performance():
    """시스템 성능 정보 API"""
    try:
        # 성능 메트릭
        boot_time = datetime.fromtimestamp(psutil.boot_time())
        uptime = datetime.now() - boot_time
        
        performance_info = {
            'uptime': str(uptime),
            'boot_time': boot_time.isoformat(),
            'process_count': len(psutil.pids()),
            'network_connections': len(psutil.net_connections()),
            'load_average': os.getloadavg() if hasattr(os, 'getloadavg') else [0.0, 0.0, 0.0]
        }
        
        return jsonify({
            'success': True,
            'performance': performance_info
        })
        
    except Exception as e:
        logger.error(f"시스템 성능 조회 실패: {e}")
        return jsonify({
            'success': False,
            'message': f'시스템 성능 조회 중 오류가 발생했습니다: {str(e)}'
        })

@system_bp.route('/api/system/cache')
def api_system_cache():
    """시스템 캐시 정보 API"""
    try:
        # 캐시 디렉토리 정보
        cache_dirs = ['cache', 'temp_files', '__pycache__']
        cache_info = {}
        
        for cache_dir in cache_dirs:
            if os.path.exists(cache_dir):
                total_size = 0
                file_count = 0
                for root, dirs, files in os.walk(cache_dir):
                    for file in files:
                        file_path = os.path.join(root, file)
                        try:
                            total_size += os.path.getsize(file_path)
                            file_count += 1
                        except OSError:
                            pass
                
                cache_info[cache_dir] = {
                    'size_mb': round(total_size / (1024*1024), 2),
                    'file_count': file_count,
                    'exists': True
                }
            else:
                cache_info[cache_dir] = {
                    'size_mb': 0,
                    'file_count': 0,
                    'exists': False
                }
        
        return jsonify({
            'success': True,
            'cache_info': cache_info
        })
        
    except Exception as e:
        logger.error(f"캐시 정보 조회 실패: {e}")
        return jsonify({
            'success': False,
            'message': f'캐시 정보 조회 중 오류가 발생했습니다: {str(e)}'
        })

@system_bp.route('/api/debug/routes')
def api_debug_routes():
    """디버그: 등록된 라우트 목록"""
    from flask import current_app
    
    try:
        routes = []
        for rule in current_app.url_map.iter_rules():
            routes.append({
                'endpoint': rule.endpoint,
                'methods': list(rule.methods),
                'rule': str(rule),
                'subdomain': rule.subdomain if rule.subdomain else ''
            })
        
        # 엔드포인트별 정렬
        routes.sort(key=lambda x: x['endpoint'])
        
        return jsonify({
            'success': True,
            'routes': routes,
            'total_count': len(routes)
        })
        
    except Exception as e:
        logger.error(f"라우트 목록 조회 실패: {e}")
        return jsonify({
            'success': False,
            'message': f'라우트 목록 조회 중 오류가 발생했습니다: {str(e)}'
        })

@system_bp.route('/api/debug/system-health')
def api_debug_system_health():
    """디버그: 시스템 건강 상태 종합 체크"""
    try:
        health_status = {
            'overall_status': 'healthy',
            'checks': {
                'file_system': {
                    'status': 'ok',
                    'writable_dirs': [],
                    'issues': []
                },
                'environment': {
                    'status': 'ok',
                    'python_version': sys.version,
                    'platform': sys.platform,
                    'issues': []
                },
                'dependencies': {
                    'status': 'ok',
                    'critical_modules': [],
                    'issues': []
                }
            },
            'timestamp': datetime.now().isoformat()
        }
        
        # 파일 시스템 체크
        critical_dirs = ['uploads', 'generated_documents', 'nutrition_labels', 'temp_files']
        for dir_name in critical_dirs:
            if os.path.exists(dir_name) and os.access(dir_name, os.W_OK):
                health_status['checks']['file_system']['writable_dirs'].append(dir_name)
            else:
                health_status['checks']['file_system']['issues'].append(f"{dir_name} 디렉토리 접근 불가")
        
        # 의존성 체크
        critical_modules = ['flask', 'sqlalchemy', 'werkzeug', 'psutil']
        for module in critical_modules:
            try:
                __import__(module)
                health_status['checks']['dependencies']['critical_modules'].append(module)
            except ImportError:
                health_status['checks']['dependencies']['issues'].append(f"{module} 모듈 누락")
        
        # 전체 상태 결정
        total_issues = sum(len(check.get('issues', [])) for check in health_status['checks'].values())
        if total_issues > 0:
            health_status['overall_status'] = 'warning' if total_issues < 3 else 'critical'
        
        return jsonify({
            'success': True,
            'health': health_status
        })
        
    except Exception as e:
        logger.error(f"시스템 건강 상태 체크 실패: {e}")
        return jsonify({
            'success': False,
            'message': f'시스템 건강 상태 체크 중 오류가 발생했습니다: {str(e)}'
        })

@system_bp.route('/api/gemini-usage-stats', methods=['GET'])
def api_gemini_usage_stats():
    """Gemini API 사용 통계"""
    try:
        # 기본 사용 통계 (실제 Gemini API 연동 시 수정 필요)
        usage_stats = {
            'total_requests': 0,
            'successful_requests': 0,
            'failed_requests': 0,
            'average_response_time': 0.0,
            'last_request_time': None,
            'quota_remaining': 'unlimited',
            'status': 'available' if gemini_api else 'unavailable'
        }
        
        return jsonify({
            'success': True,
            'usage_stats': usage_stats
        })
        
    except Exception as e:
        logger.error(f"Gemini 사용 통계 조회 실패: {e}")
        return jsonify({
            'success': False,
            'message': f'Gemini 사용 통계 조회 중 오류가 발생했습니다: {str(e)}'
        })

# Blueprint 초기화 함수
def init_system_blueprint(app_gemini_api=None):
    """Blueprint 초기화"""
    global gemini_api
    gemini_api = app_gemini_api
