import sqlite3
import json
from datetime import datetime
import os

# PostgreSQL 연결 (선택적)
try:
    import psycopg2
    from psycopg2.extras import RealDictCursor
    PSYCOPG2_AVAILABLE = True
except ImportError:
    PSYCOPG2_AVAILABLE = False
    print("psycopg2 없음. SQLite만 사용")

class ProjectDatabase:
    def __init__(self, db_path='projects.db'):
        self.db_path = db_path
        self.use_postgres = PSYCOPG2_AVAILABLE and os.environ.get('DATABASE_URL') and 'postgres' in os.environ.get('DATABASE_URL', '')
        self.init_database()
    
    def init_database(self):
        """데이터베이스 테이블 초기화"""
        if self.use_postgres:
            self._init_postgres()
        else:
            self._init_sqlite()
    
    def _init_sqlite(self):
        """SQLite 데이터베이스 초기화"""
        conn = sqlite3.connect(self.db_path)
        conn.execute('PRAGMA encoding = "UTF-8"')
        conn.execute('PRAGMA foreign_keys = ON')
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT,
                target_country TEXT NOT NULL,
                product_name TEXT NOT NULL,
                expected_date TEXT,
                priority TEXT DEFAULT '보통',
                status TEXT DEFAULT '진행중',
                progress INTEGER DEFAULT 10,
                created_at TEXT NOT NULL,
                last_updated TEXT NOT NULL,
                data TEXT  -- JSON 형태로 추가 데이터 저장
            )
        ''')
        
        # 인덱스 생성
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_projects_status ON projects(status)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_projects_country ON projects(target_country)')
        
        conn.commit()
        conn.close()
    
    def _init_postgres(self):
        """PostgreSQL 데이터베이스 초기화"""
        if not PSYCOPG2_AVAILABLE:
            raise ImportError("psycopg2가 설치되지 않음")
        try:
            conn = psycopg2.connect(os.environ.get('DATABASE_URL'))
            cursor = conn.cursor()
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS projects (
                    id SERIAL PRIMARY KEY,
                    name VARCHAR(255) NOT NULL,
                    description TEXT,
                    target_country VARCHAR(100) NOT NULL,
                    product_name VARCHAR(255) NOT NULL,
                    expected_date DATE,
                    priority VARCHAR(50) DEFAULT '보통',
                    status VARCHAR(50) DEFAULT '진행중',
                    progress INTEGER DEFAULT 10,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    data JSONB
                )
            ''')
            
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"PostgreSQL 초기화 실패, SQLite로 폴백: {e}")
            self.use_postgres = False
            self._init_sqlite()
    
    def create_project(self, project_data):
        """새 프로젝트 생성"""
        if self.use_postgres:
            return self._create_project_postgres(project_data)
        else:
            return self._create_project_sqlite(project_data)
    
    def _create_project_sqlite(self, project_data):
        """SQLite 프로젝트 생성"""
        conn = sqlite3.connect(self.db_path)
        conn.execute('PRAGMA encoding = "UTF-8"')
        conn.execute('PRAGMA foreign_keys = ON')
        cursor = conn.cursor()
        
        current_date = datetime.now().strftime('%Y-%m-%d')
        
        # 데이터 정리 및 검증
        name = str(project_data.get('name', '')).strip()
        description = str(project_data.get('description', '')).strip()
        target_country = str(project_data.get('target_country', '')).strip()
        product_name = str(project_data.get('product_name', '')).strip()
        expected_date = str(project_data.get('expected_date', '')).strip()
        priority = str(project_data.get('priority', '보통')).strip()
        status = str(project_data.get('status', '진행중')).strip()
        progress = int(project_data.get('progress', 10))
        
        cursor.execute('''
            INSERT INTO projects 
            (name, description, target_country, product_name, 
             expected_date, priority, status, progress, created_at, last_updated, data)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            name,
            description,
            target_country,
            product_name,
            expected_date,
            priority,
            status,
            progress,
            current_date,
            current_date,
            json.dumps(project_data, ensure_ascii=False)
        ))
        
        conn.commit()
        project_id = cursor.lastrowid
        conn.close()
        
        return project_id
    
    def _create_project_postgres(self, project_data):
        """PostgreSQL 프로젝트 생성"""
        if not PSYCOPG2_AVAILABLE:
            raise ImportError("psycopg2가 설치되지 않음")
        try:
            conn = psycopg2.connect(os.environ.get('DATABASE_URL'))
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO projects 
                (name, description, target_country, product_name, 
                 expected_date, priority, status, progress, data)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
            ''', (
                project_data.get('name', ''),
                project_data.get('description', ''),
                project_data.get('target_country', ''),
                project_data.get('product_name', ''),
                project_data.get('expected_date') or None,
                project_data.get('priority', '보통'),
                project_data.get('status', '진행중'),
                project_data.get('progress', 10),
                json.dumps(project_data, ensure_ascii=False)
            ))
            
            project_id = cursor.fetchone()[0]
            conn.commit()
            conn.close()
            
            return project_id
        except Exception as e:
            print(f"PostgreSQL 프로젝트 생성 실패, SQLite로 폴백: {e}")
            self.use_postgres = False
            return self._create_project_sqlite(project_data)
    
    def get_all_projects(self):
        """모든 프로젝트 조회"""
        if self.use_postgres:
            return self._get_all_projects_postgres()
        else:
            return self._get_all_projects_sqlite()
    
    def _get_all_projects_sqlite(self):
        """SQLite 프로젝트 조회"""
        conn = sqlite3.connect(self.db_path)
        conn.execute('PRAGMA encoding = "UTF-8"')
        conn.execute('PRAGMA foreign_keys = ON')
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM projects ORDER BY created_at DESC')
        rows = cursor.fetchall()
        
        projects = []
        for row in rows:
            project = {
                'id': row[0],
                'name': row[1],
                'description': row[2],
                'target_country': row[3],
                'product_name': row[4],
                'expected_date': row[5],
                'priority': row[6],
                'status': row[7],
                'progress': row[8],
                'created_at': row[9],
                'last_updated': row[10]
            }
            projects.append(project)
        
        conn.close()
        return projects
    
    def _get_all_projects_postgres(self):
        """PostgreSQL 프로젝트 조회"""
        if not PSYCOPG2_AVAILABLE:
            raise ImportError("psycopg2가 설치되지 않음")
        try:
            conn = psycopg2.connect(os.environ.get('DATABASE_URL'))
            cursor = conn.cursor(cursor_factory=RealDictCursor)
            
            cursor.execute('SELECT * FROM projects ORDER BY created_at DESC')
            rows = cursor.fetchall()
            
            projects = []
            for row in rows:
                project = {
                    'id': row['id'],
                    'name': row['name'],
                    'description': row['description'],
                    'target_country': row['target_country'],
                    'product_name': row['product_name'],
                    'expected_date': row['expected_date'].strftime('%Y-%m-%d') if row['expected_date'] else '',
                    'priority': row['priority'],
                    'status': row['status'],
                    'progress': row['progress'],
                    'created_at': row['created_at'].strftime('%Y-%m-%d'),
                    'last_updated': row['last_updated'].strftime('%Y-%m-%d')
                }
                projects.append(project)
            
            conn.close()
            return projects
        except Exception as e:
            print(f"PostgreSQL 프로젝트 조회 실패, SQLite로 폴백: {e}")
            self.use_postgres = False
            return self._get_all_projects_sqlite()
    
    def update_project(self, project_id, update_data):
        """프로젝트 업데이트"""
        conn = sqlite3.connect(self.db_path)
        conn.execute('PRAGMA encoding = "UTF-8"')
        cursor = conn.cursor()
        
        current_date = datetime.now().strftime('%Y-%m-%d')
        
        cursor.execute('''
            UPDATE projects 
            SET name=?, description=?, target_country=?, product_name=?,
                expected_date=?, priority=?, status=?, progress=?, 
                last_updated=?, data=?
            WHERE id=?
        ''', (
            update_data.get('name', ''),
            update_data.get('description', ''),
            update_data.get('target_country', ''),
            update_data.get('product_name', ''),
            update_data.get('expected_date', ''),
            update_data.get('priority', '보통'),
            update_data.get('status', '진행중'),
            update_data.get('progress', 10),
            current_date,
            json.dumps(update_data, ensure_ascii=False),
            project_id
        ))
        
        conn.commit()
        conn.close()
    
    def delete_project(self, project_id):
        """프로젝트 삭제"""
        conn = sqlite3.connect(self.db_path)
        conn.execute('PRAGMA encoding = "UTF-8"')
        cursor = conn.cursor()
        
        cursor.execute('DELETE FROM projects WHERE id=?', (project_id,))
        
        conn.commit()
        conn.close()

# 전역 데이터베이스 인스턴스
project_db = ProjectDatabase()
