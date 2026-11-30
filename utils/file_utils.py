#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
파일 유틸리티 함수들
"""

import os
from datetime import datetime
from werkzeug.utils import secure_filename

ALLOWED_EXTENSIONS = {'txt', 'pdf', 'png', 'jpg', 'jpeg', 'gif', 'xlsx', 'xls', 'csv'}

def allowed_file(filename):
    """허용된 파일 확장자인지 확인"""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def save_uploaded_file(file, upload_folder):
    """업로드된 파일 저장"""
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        timestamp = generate_timestamp()
        filename = f"{timestamp}_{filename}"
        
        os.makedirs(upload_folder, exist_ok=True)
        filepath = os.path.join(upload_folder, filename)
        file.save(filepath)
        
        return {
            'filename': filename,
            'filepath': filepath,
            'original_name': file.filename
        }
    return None

def generate_timestamp():
    """타임스탬프 생성"""
    return datetime.now().strftime('%Y%m%d_%H%M%S')