#!/usr/bin/env python3
"""
WSGI entry point for EasyTrax Export Support System
Production deployment with Gunicorn
"""

import os
import sys
from pathlib import Path

# 프로젝트 루트를 Python 경로에 추가
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

# 환경변수 로드
from dotenv import load_dotenv
load_dotenv()

# Flask 앱 import (메인 애플리케이션)
from app import app

if __name__ == "__main__":
    # 개발 환경에서 직접 실행
    port = int(os.environ.get('PORT', 5000))
    debug = os.environ.get('FLASK_DEBUG', '0') == '1'
    app.run(host='0.0.0.0', port=port, debug=debug)


