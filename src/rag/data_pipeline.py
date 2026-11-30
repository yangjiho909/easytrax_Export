#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
📊 KATI RAG 데이터 파이프라인 시스템
- 마크다운 규제 문서 수집 및 정규화
- 증분 인덱싱 및 자동 업데이트
- 데이터 품질 관리 및 검증
"""

import os
import json
import yaml
import hashlib
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, asdict
import logging
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
import schedule
import time
import threading

# RAG 시스템 임포트
from .document_processor import DocumentProcessor
from .vector_store import VectorStore
from .embedding_model import EmbeddingModel

# 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@dataclass
class DocumentMetadata:
    """문서 메타데이터"""
    file_path: str
    file_hash: str
    last_modified: datetime
    document_type: str
    country: Optional[str] = None
    category: Optional[str] = None
    version: Optional[str] = None
    source: Optional[str] = None
    tags: List[str] = None
    language: Optional[str] = None
    status: str = "active"  # active, deprecated, draft
    
    def __post_init__(self):
        if self.tags is None:
            self.tags = []

@dataclass
class PipelineStatus:
    """파이프라인 상태"""
    total_documents: int = 0
    processed_documents: int = 0
    failed_documents: int = 0
    last_update: Optional[datetime] = None
    is_running: bool = False
    errors: List[str] = None
    
    def __post_init__(self):
        if self.errors is None:
            self.errors = []

class DocumentCollector:
    """문서 수집기"""
    
    def __init__(self, source_directories: List[str]):
        self.source_directories = source_directories
        self.supported_extensions = {'.md', '.markdown', '.txt', '.pdf'}
        
    def scan_documents(self) -> List[Path]:
        """지원 디렉토리에서 문서 스캔"""
        documents = []
        
        for directory in self.source_directories:
            if not os.path.exists(directory):
                logger.warning(f"디렉토리가 존재하지 않습니다: {directory}")
                continue
                
            for root, dirs, files in os.walk(directory):
                for file in files:
                    file_path = Path(root) / file
                    if file_path.suffix.lower() in self.supported_extensions:
                        documents.append(file_path)
        
        logger.info(f"총 {len(documents)}개 문서 발견")
        return documents
    
    def get_document_hash(self, file_path: Path) -> str:
        """파일 해시값 계산"""
        with open(file_path, 'rb') as f:
            content = f.read()
            return hashlib.md5(content).hexdigest()
    
    def extract_metadata_from_filename(self, file_path: Path) -> Dict[str, Any]:
        """파일명에서 메타데이터 추출"""
        filename = file_path.stem
        parts = filename.split('_')
        
        metadata = {}
        
        # 국가 코드 추출 (예: china_regulations.md)
        country_mapping = {
            'china': '중국', 'chinese': '중국',
            'usa': '미국', 'american': '미국', 'us': '미국',
            'korea': '한국', 'korean': '한국', 'kr': '한국',
            'japan': '일본', 'japanese': '일본', 'jp': '일본',
            'vietnam': '베트남', 'vietnamese': '베트남', 'vn': '베트남'
        }
        
        for part in parts:
            part_lower = part.lower()
            if part_lower in country_mapping:
                metadata['country'] = country_mapping[part_lower]
                break
        
        # 카테고리 추출
        category_keywords = {
            'regulations': '규정', 'rules': '규칙', 'standards': '표준',
            'guidelines': '가이드라인', 'requirements': '요구사항',
            'procedures': '절차', 'policies': '정책'
        }
        
        for part in parts:
            part_lower = part.lower()
            if part_lower in category_keywords:
                metadata['category'] = category_keywords[part_lower]
                break
        
        return metadata

class DocumentNormalizer:
    """문서 정규화기"""
    
    def __init__(self):
        self.required_fields = ['title', 'content', 'metadata']
        self.schema_validators = {
            'regulations': self._validate_regulation_schema,
            'guidelines': self._validate_guideline_schema,
            'standards': self._validate_standard_schema
        }
    
    def normalize_document(self, file_path: Path, content: str) -> Dict[str, Any]:
        """문서 정규화"""
        try:
            # YAML front matter 파싱
            yaml_data, markdown_content = self._parse_yaml_front_matter(content)
            
            # 기본 메타데이터 설정
            normalized = {
                'file_path': str(file_path),
                'title': yaml_data.get('title', file_path.stem),
                'content': markdown_content.strip(),
                'metadata': yaml_data,
                'normalized_at': datetime.now().isoformat()
            }
            
            # 스키마 검증
            doc_type = yaml_data.get('type', 'general')
            if doc_type in self.schema_validators:
                self.schema_validators[doc_type](normalized)
            
            return normalized
            
        except Exception as e:
            logger.error(f"문서 정규화 실패 {file_path}: {e}")
            raise
    
    def _parse_yaml_front_matter(self, content: str) -> Tuple[Dict[str, Any], str]:
        """YAML front matter 파싱"""
        lines = content.split('\n')
        yaml_lines = []
        markdown_lines = []
        in_yaml = False
        
        for line in lines:
            if line.strip() == '---':
                if not in_yaml:
                    in_yaml = True
                else:
                    in_yaml = False
                continue
            
            if in_yaml:
                yaml_lines.append(line)
            else:
                markdown_lines.append(line)
        
        # YAML 파싱
        yaml_content = '\n'.join(yaml_lines)
        if yaml_content.strip():
            try:
                yaml_data = yaml.safe_load(yaml_content) or {}
            except yaml.YAMLError as e:
                logger.warning(f"YAML 파싱 오류: {e}")
                yaml_data = {}
        else:
            yaml_data = {}
        
        return yaml_data, '\n'.join(markdown_lines)
    
    def _validate_regulation_schema(self, doc: Dict[str, Any]):
        """규정 문서 스키마 검증"""
        required_fields = ['country', 'category', 'effective_date']
        for field in required_fields:
            if field not in doc['metadata']:
                logger.warning(f"규정 문서에 필수 필드 누락: {field}")
    
    def _validate_guideline_schema(self, doc: Dict[str, Any]):
        """가이드라인 문서 스키마 검증"""
        required_fields = ['version', 'last_updated']
        for field in required_fields:
            if field not in doc['metadata']:
                logger.warning(f"가이드라인 문서에 필수 필드 누락: {field}")
    
    def _validate_standard_schema(self, doc: Dict[str, Any]):
        """표준 문서 스키마 검증"""
        required_fields = ['standard_code', 'issuing_body']
        for field in required_fields:
            if field not in doc['metadata']:
                logger.warning(f"표준 문서에 필수 필드 누락: {field}")

class IncrementalIndexer:
    """증분 인덱서"""
    
    def __init__(self, vector_store: VectorStore, embedding_model: EmbeddingModel):
        self.vector_store = vector_store
        self.embedding_model = embedding_model
        self.document_processor = DocumentProcessor()
        self.index_metadata_file = "index_metadata.json"
        self.load_index_metadata()
    
    def load_index_metadata(self):
        """인덱스 메타데이터 로드"""
        try:
            if os.path.exists(self.index_metadata_file):
                with open(self.index_metadata_file, 'r', encoding='utf-8') as f:
                    self.index_metadata = json.load(f)
            else:
                self.index_metadata = {}
        except Exception as e:
            logger.error(f"인덱스 메타데이터 로드 실패: {e}")
            self.index_metadata = {}
    
    def save_index_metadata(self):
        """인덱스 메타데이터 저장"""
        try:
            with open(self.index_metadata_file, 'w', encoding='utf-8') as f:
                json.dump(self.index_metadata, f, ensure_ascii=False, indent=2, default=str)
        except Exception as e:
            logger.error(f"인덱스 메타데이터 저장 실패: {e}")
    
    def needs_update(self, file_path: str, file_hash: str) -> bool:
        """업데이트 필요 여부 확인"""
        if file_path not in self.index_metadata:
            return True
        
        stored_hash = self.index_metadata[file_path].get('hash')
        return stored_hash != file_hash
    
    def update_document(self, file_path: str, normalized_doc: Dict[str, Any], file_hash: str):
        """문서 업데이트"""
        try:
            # 문서 청킹
            chunks = self.document_processor.create_chunks(normalized_doc['content'])
            
            # 벡터 저장소에 추가/업데이트
            for i, chunk in enumerate(chunks):
                chunk_id = f"{file_path}_{i}"
                
                # 메타데이터 준비
                chunk_metadata = {
                    'file_path': file_path,
                    'chunk_index': i,
                    'title': normalized_doc['title'],
                    'country': normalized_doc['metadata'].get('country'),
                    'category': normalized_doc['metadata'].get('category'),
                    'type': normalized_doc['metadata'].get('type', 'general'),
                    'chunk_content': chunk
                }
                
                # 벡터 저장소에 추가
                self.vector_store.add_document(
                    document_id=chunk_id,
                    content=chunk,
                    metadata=chunk_metadata
                )
            
            # 인덱스 메타데이터 업데이트
            self.index_metadata[file_path] = {
                'hash': file_hash,
                'last_updated': datetime.now().isoformat(),
                'chunks_count': len(chunks),
                'title': normalized_doc['title']
            }
            
            self.save_index_metadata()
            logger.info(f"문서 업데이트 완료: {file_path} ({len(chunks)} 청크)")
            
        except Exception as e:
            logger.error(f"문서 업데이트 실패 {file_path}: {e}")
            raise
    
    def rebuild_index(self, documents: List[Dict[str, Any]]):
        """전체 인덱스 재구성"""
        logger.info("전체 인덱스 재구성 시작...")
        
        # 기존 인덱스 초기화
        self.vector_store.clear()
        self.index_metadata = {}
        
        # 모든 문서 처리
        for doc in documents:
            try:
                file_path = doc['file_path']
                file_hash = doc.get('file_hash', '')
                self.update_document(file_path, doc, file_hash)
            except Exception as e:
                logger.error(f"인덱스 재구성 중 오류 {file_path}: {e}")
        
        logger.info("전체 인덱스 재구성 완료")

class DataQualityManager:
    """데이터 품질 관리자"""
    
    def __init__(self):
        self.quality_metrics = {
            'completeness': 0.0,
            'consistency': 0.0,
            'accuracy': 0.0,
            'timeliness': 0.0
        }
    
    def assess_document_quality(self, doc: Dict[str, Any]) -> Dict[str, float]:
        """문서 품질 평가"""
        scores = {}
        
        # 완성도 평가
        scores['completeness'] = self._assess_completeness(doc)
        
        # 일관성 평가
        scores['consistency'] = self._assess_consistency(doc)
        
        # 정확성 평가
        scores['accuracy'] = self._assess_accuracy(doc)
        
        # 시의성 평가
        scores['timeliness'] = self._assess_timeliness(doc)
        
        return scores
    
    def _assess_completeness(self, doc: Dict[str, Any]) -> float:
        """완성도 평가"""
        required_fields = ['title', 'content', 'metadata']
        present_fields = sum(1 for field in required_fields if field in doc and doc[field])
        return present_fields / len(required_fields)
    
    def _assess_consistency(self, doc: Dict[str, Any]) -> float:
        """일관성 평가"""
        # 메타데이터 일관성 검사
        metadata = doc.get('metadata', {})
        consistency_score = 1.0
        
        # 국가 코드 일관성
        if 'country' in metadata:
            country = metadata['country']
            if isinstance(country, str) and len(country) > 0:
                consistency_score *= 1.0
            else:
                consistency_score *= 0.5
        
        return consistency_score
    
    def _assess_accuracy(self, doc: Dict[str, Any]) -> float:
        """정확성 평가"""
        # 기본 정확성 점수
        accuracy_score = 1.0
        
        # 내용 길이 검사
        content = doc.get('content', '')
        if len(content) < 10:
            accuracy_score *= 0.5
        
        return accuracy_score
    
    def _assess_timeliness(self, doc: Dict[str, Any]) -> float:
        """시의성 평가"""
        metadata = doc.get('metadata', {})
        last_updated = metadata.get('last_updated')
        
        if not last_updated:
            return 0.5
        
        try:
            update_date = datetime.fromisoformat(last_updated.replace('Z', '+00:00'))
            days_old = (datetime.now() - update_date).days
            
            if days_old < 30:
                return 1.0
            elif days_old < 90:
                return 0.8
            elif days_old < 365:
                return 0.6
            else:
                return 0.4
        except:
            return 0.5

class DataPipeline:
    """데이터 파이프라인 메인 클래스"""
    
    def __init__(self, 
                 source_directories: List[str],
                 vector_store: VectorStore,
                 embedding_model: EmbeddingModel):
        
        self.collector = DocumentCollector(source_directories)
        self.normalizer = DocumentNormalizer()
        self.indexer = IncrementalIndexer(vector_store, embedding_model)
        self.quality_manager = DataQualityManager()
        self.status = PipelineStatus()
        
        # 파일 감시 설정
        self.file_watcher = None
        self.setup_file_watcher()
    
    def setup_file_watcher(self):
        """파일 변경 감시 설정"""
        try:
            self.file_watcher = Observer()
            
            for directory in self.source_directories:
                if os.path.exists(directory):
                    event_handler = DocumentChangeHandler(self)
                    self.file_watcher.schedule(event_handler, directory, recursive=True)
            
            self.file_watcher.start()
            logger.info("파일 변경 감시 시작")
            
        except Exception as e:
            logger.error(f"파일 감시 설정 실패: {e}")
    
    def run_initial_processing(self):
        """초기 문서 처리"""
        logger.info("초기 문서 처리 시작...")
        
        try:
            self.status.is_running = True
            self.status.last_update = datetime.now()
            
            # 문서 스캔
            documents = self.collector.scan_documents()
            self.status.total_documents = len(documents)
            
            processed_docs = []
            
            for doc_path in documents:
                try:
                    # 문서 읽기
                    with open(doc_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                    
                    # 해시 계산
                    file_hash = self.collector.get_document_hash(doc_path)
                    
                    # 정규화
                    normalized_doc = self.normalizer.normalize_document(doc_path, content)
                    normalized_doc['file_hash'] = file_hash
                    
                    # 품질 평가
                    quality_scores = self.quality_manager.assess_document_quality(normalized_doc)
                    normalized_doc['quality_scores'] = quality_scores
                    
                    # 인덱싱
                    if self.indexer.needs_update(str(doc_path), file_hash):
                        self.indexer.update_document(str(doc_path), normalized_doc, file_hash)
                        self.status.processed_documents += 1
                    
                    processed_docs.append(normalized_doc)
                    
                except Exception as e:
                    logger.error(f"문서 처리 실패 {doc_path}: {e}")
                    self.status.failed_documents += 1
                    self.status.errors.append(f"{doc_path}: {str(e)}")
            
            logger.info(f"초기 처리 완료: {self.status.processed_documents}개 성공, {self.status.failed_documents}개 실패")
            
        except Exception as e:
            logger.error(f"초기 처리 중 오류: {e}")
            self.status.errors.append(f"초기 처리 오류: {str(e)}")
        
        finally:
            self.status.is_running = False
    
    def run_incremental_update(self):
        """증분 업데이트 실행"""
        logger.info("증분 업데이트 시작...")
        
        try:
            self.status.is_running = True
            self.status.last_update = datetime.now()
            
            # 변경된 문서만 처리
            documents = self.collector.scan_documents()
            updated_count = 0
            
            for doc_path in documents:
                try:
                    file_hash = self.collector.get_document_hash(doc_path)
                    
                    if self.indexer.needs_update(str(doc_path), file_hash):
                        with open(doc_path, 'r', encoding='utf-8') as f:
                            content = f.read()
                        
                        normalized_doc = self.normalizer.normalize_document(doc_path, content)
                        normalized_doc['file_hash'] = file_hash
                        
                        self.indexer.update_document(str(doc_path), normalized_doc, file_hash)
                        updated_count += 1
                
                except Exception as e:
                    logger.error(f"증분 업데이트 실패 {doc_path}: {e}")
                    self.status.errors.append(f"{doc_path}: {str(e)}")
            
            logger.info(f"증분 업데이트 완료: {updated_count}개 문서 업데이트")
            
        except Exception as e:
            logger.error(f"증분 업데이트 중 오류: {e}")
            self.status.errors.append(f"증분 업데이트 오류: {str(e)}")
        
        finally:
            self.status.is_running = False
    
    def schedule_updates(self):
        """정기 업데이트 스케줄링"""
        # 매시간 증분 업데이트
        schedule.every().hour.do(self.run_incremental_update)
        
        # 매일 새벽 2시 전체 재구성
        schedule.every().day.at("02:00").do(self.run_initial_processing)
        
        logger.info("정기 업데이트 스케줄링 완료")
    
    def start_scheduler(self):
        """스케줄러 시작"""
        def run_scheduler():
            while True:
                schedule.run_pending()
                time.sleep(60)
        
        scheduler_thread = threading.Thread(target=run_scheduler, daemon=True)
        scheduler_thread.start()
        logger.info("스케줄러 시작")
    
    def get_status(self) -> PipelineStatus:
        """파이프라인 상태 반환"""
        return self.status
    
    def stop(self):
        """파이프라인 중지"""
        if self.file_watcher:
            self.file_watcher.stop()
            self.file_watcher.join()
        
        logger.info("데이터 파이프라인 중지")

class DocumentChangeHandler(FileSystemEventHandler):
    """파일 변경 이벤트 핸들러"""
    
    def __init__(self, pipeline: DataPipeline):
        self.pipeline = pipeline
    
    def on_modified(self, event):
        if not event.is_directory and event.src_path.endswith(('.md', '.markdown', '.txt')):
            logger.info(f"파일 변경 감지: {event.src_path}")
            # 변경된 파일 처리
            self.pipeline.run_incremental_update()
    
    def on_created(self, event):
        if not event.is_directory and event.src_path.endswith(('.md', '.markdown', '.txt')):
            logger.info(f"새 파일 생성: {event.src_path}")
            # 새 파일 처리
            self.pipeline.run_incremental_update()
    
    def on_deleted(self, event):
        if not event.is_directory and event.src_path.endswith(('.md', '.markdown', '.txt')):
            logger.info(f"파일 삭제: {event.src_path}")
            # 삭제된 파일 처리
            self.pipeline.run_incremental_update()

# 사용 예시
if __name__ == "__main__":
    # RAG 시스템 초기화
    embedding_model = EmbeddingModel("local")
    vector_store = VectorStore("local", store_path="kati_vector_store", dimension=384)
    
    # 데이터 파이프라인 초기화
    source_dirs = ["regulations", "guidelines", "standards"]
    pipeline = DataPipeline(source_dirs, vector_store, embedding_model)
    
    # 초기 처리 실행
    pipeline.run_initial_processing()
    
    # 스케줄러 시작
    pipeline.schedule_updates()
    pipeline.start_scheduler()
    
    try:
        # 메인 루프
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pipeline.stop()
        print("파이프라인 중지됨")
