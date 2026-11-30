#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
📄 문서 처리 및 청킹 시스템
- 마크다운, PDF, 텍스트 등 다양한 형식 지원
- 의미 단위 청킹 (의미적 경계를 고려한 분할)
- 메타데이터 추출 및 정규화
- 전처리 및 정제
"""

import os
import re
import logging
from typing import List, Dict, Any, Optional, Tuple, Union
from dataclasses import dataclass
from datetime import datetime
import hashlib
import json

# 마크다운 처리
try:
    import markdown
    from markdown.extensions import codehilite, tables, toc
    MARKDOWN_AVAILABLE = True
except ImportError:
    MARKDOWN_AVAILABLE = False

# PDF 처리
try:
    import PyPDF2
    PDF_AVAILABLE = True
except ImportError:
    try:
        import pypdf
        PDF_AVAILABLE = True
    except ImportError:
        PDF_AVAILABLE = False

# 텍스트 처리
try:
    import nltk
    from nltk.tokenize import sent_tokenize, word_tokenize
    from nltk.corpus import stopwords
    NLTK_AVAILABLE = True
except ImportError:
    NLTK_AVAILABLE = False

@dataclass
class DocumentChunk:
    """문서 청크 데이터 구조"""
    id: str
    content: str
    metadata: Dict[str, Any]
    chunk_index: int
    total_chunks: int
    source_document: str
    chunk_type: str  # "section", "paragraph", "sentence"
    parent_section: Optional[str] = None
    created_at: Optional[str] = None

@dataclass
class ProcessingResult:
    """문서 처리 결과"""
    document_id: str
    chunks: List[DocumentChunk]
    metadata: Dict[str, Any]
    processing_time: float
    chunk_count: int
    errors: List[str]

class DocumentProcessor:
    """문서 처리 및 청킹 시스템"""
    
    def __init__(self, chunk_size: int = 1000, chunk_overlap: int = 200):
        """
        문서 프로세서 초기화
        
        Args:
            chunk_size: 청크 크기 (문자 수)
            chunk_overlap: 청크 간 겹치는 문자 수
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        
        # NLTK 초기화
        if NLTK_AVAILABLE:
            try:
                nltk.data.find('tokenizers/punkt')
            except LookupError:
                nltk.download('punkt')
            
            try:
                nltk.data.find('corpora/stopwords')
            except LookupError:
                nltk.download('stopwords')
        
        logging.info(f"문서 프로세서 초기화 완료 (청크 크기: {chunk_size}, 겹침: {chunk_overlap})")
    
    def process_document(self, file_path: str, document_type: Optional[str] = None) -> ProcessingResult:
        """문서 처리 및 청킹"""
        start_time = datetime.now()
        errors = []
        
        try:
            # 문서 타입 자동 감지
            if document_type is None:
                document_type = self._detect_document_type(file_path)
            
            # 문서 내용 추출
            if document_type == "markdown":
                content = self._extract_markdown_content(file_path)
            elif document_type == "pdf":
                content = self._extract_pdf_content(file_path)
            elif document_type == "text":
                content = self._extract_text_content(file_path)
            else:
                raise ValueError(f"지원하지 않는 문서 타입: {document_type}")
            
            # 메타데이터 추출
            metadata = self._extract_metadata(file_path, document_type, content)
            
            # 청킹
            chunks = self._create_chunks(content, metadata, file_path)
            
            processing_time = (datetime.now() - start_time).total_seconds()
            
            return ProcessingResult(
                document_id=metadata.get("document_id", ""),
                chunks=chunks,
                metadata=metadata,
                processing_time=processing_time,
                chunk_count=len(chunks),
                errors=errors
            )
            
        except Exception as e:
            errors.append(str(e))
            logging.error(f"문서 처리 실패: {e}")
            
            processing_time = (datetime.now() - start_time).total_seconds()
            return ProcessingResult(
                document_id="",
                chunks=[],
                metadata={},
                processing_time=processing_time,
                chunk_count=0,
                errors=errors
            )
    
    def _detect_document_type(self, file_path: str) -> str:
        """파일 확장자로 문서 타입 감지"""
        ext = os.path.splitext(file_path)[1].lower()
        
        if ext in ['.md', '.markdown']:
            return "markdown"
        elif ext == '.pdf':
            return "pdf"
        elif ext in ['.txt', '.text']:
            return "text"
        else:
            # 기본값은 텍스트
            return "text"
    
    def _extract_markdown_content(self, file_path: str) -> str:
        """마크다운 파일 내용 추출"""
        if not MARKDOWN_AVAILABLE:
            logging.warning("markdown 라이브러리가 설치되지 않아 기본 텍스트로 처리합니다.")
            return self._extract_text_content(file_path)
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 마크다운을 HTML로 변환
            md = markdown.Markdown(
                extensions=['codehilite', 'tables', 'toc'],
                output_format='html'
            )
            html_content = md.convert(content)
            
            # HTML 태그 제거하여 순수 텍스트 추출
            clean_text = re.sub(r'<[^>]+>', '', html_content)
            clean_text = re.sub(r'\s+', ' ', clean_text).strip()
            
            return clean_text
            
        except Exception as e:
            logging.error(f"마크다운 처리 실패: {e}")
            # 실패 시 기본 텍스트 처리
            return self._extract_text_content(file_path)
    
    def _extract_pdf_content(self, file_path: str) -> str:
        """PDF 파일 내용 추출"""
        if not PDF_AVAILABLE:
            logging.warning("PDF 라이브러리가 설치되지 않아 텍스트 추출을 할 수 없습니다.")
            return ""
        
        try:
            content = ""
            
            with open(file_path, 'rb') as f:
                if 'PyPDF2' in globals():
                    pdf_reader = PyPDF2.PdfReader(f)
                else:
                    pdf_reader = pypdf.PdfReader(f)
                
                for page_num in range(len(pdf_reader.pages)):
                    page = pdf_reader.pages[page_num]
                    content += page.extract_text() + "\n"
            
            return content.strip()
            
        except Exception as e:
            logging.error(f"PDF 처리 실패: {e}")
            return ""
    
    def _extract_text_content(self, file_path: str) -> str:
        """텍스트 파일 내용 추출"""
        try:
            # 인코딩 자동 감지 시도
            encodings = ['utf-8', 'cp949', 'euc-kr', 'latin-1']
            
            for encoding in encodings:
                try:
                    with open(file_path, 'r', encoding=encoding) as f:
                        content = f.read()
                    return content.strip()
                except UnicodeDecodeError:
                    continue
            
            # 모든 인코딩 실패 시 바이너리로 읽기
            with open(file_path, 'rb') as f:
                content = f.read()
                return content.decode('utf-8', errors='ignore').strip()
                
        except Exception as e:
            logging.error(f"텍스트 파일 읽기 실패: {e}")
            return ""
    
    def _extract_metadata(self, file_path: str, document_type: str, content: str) -> Dict[str, Any]:
        """문서 메타데이터 추출"""
        file_stat = os.stat(file_path)
        
        # 기본 메타데이터
        metadata = {
            "document_id": self._generate_document_id(file_path, content),
            "file_path": file_path,
            "file_name": os.path.basename(file_path),
            "file_size": file_stat.st_size,
            "document_type": document_type,
            "created_at": datetime.fromtimestamp(file_stat.st_ctime).isoformat(),
            "modified_at": datetime.fromtimestamp(file_stat.st_mtime).isoformat(),
            "content_length": len(content),
            "language": self._detect_language(content)
        }
        
        # 문서 타입별 추가 메타데이터
        if document_type == "markdown":
            metadata.update(self._extract_markdown_metadata(content))
        elif document_type == "pdf":
            metadata.update(self._extract_pdf_metadata(file_path))
        
        return metadata
    
    def _extract_markdown_metadata(self, content: str) -> Dict[str, Any]:
        """마크다운 메타데이터 추출 (YAML front matter 등)"""
        metadata = {}
        
        # YAML front matter 추출
        yaml_match = re.match(r'^---\s*\n(.*?)\n---\s*\n', content, re.DOTALL)
        if yaml_match:
            try:
                import yaml
                yaml_content = yaml_match.group(1)
                metadata.update(yaml.safe_load(yaml_content))
            except ImportError:
                logging.warning("PyYAML이 설치되지 않아 YAML 메타데이터를 파싱할 수 없습니다.")
        
        # 제목 추출
        title_match = re.search(r'^#\s+(.+)$', content, re.MULTILINE)
        if title_match:
            metadata["title"] = title_match.group(1).strip()
        
        # 헤딩 구조 추출
        headings = re.findall(r'^(#{1,6})\s+(.+)$', content, re.MULTILINE)
        metadata["headings"] = [{"level": len(h[0]), "text": h[1].strip()} for h in headings]
        
        return metadata
    
    def _extract_pdf_metadata(self, file_path: str) -> Dict[str, Any]:
        """PDF 메타데이터 추출"""
        metadata = {}
        
        try:
            with open(file_path, 'rb') as f:
                if 'PyPDF2' in globals():
                    pdf_reader = PyPDF2.PdfReader(f)
                else:
                    pdf_reader = pypdf.PdfReader(f)
                
                if pdf_reader.metadata:
                    metadata["pdf_metadata"] = dict(pdf_reader.metadata)
                
                metadata["page_count"] = len(pdf_reader.pages)
                
        except Exception as e:
            logging.error(f"PDF 메타데이터 추출 실패: {e}")
        
        return metadata
    
    def _detect_language(self, content: str) -> str:
        """언어 감지 (간단한 휴리스틱)"""
        # 한국어 문자 비율 계산
        korean_chars = len(re.findall(r'[가-힣]', content))
        total_chars = len(re.findall(r'[a-zA-Z가-힣]', content))
        
        if total_chars == 0:
            return "unknown"
        
        korean_ratio = korean_chars / total_chars
        
        if korean_ratio > 0.3:
            return "ko"
        elif korean_ratio > 0.1:
            return "mixed"
        else:
            return "en"
    
    def _generate_document_id(self, file_path: str, content: str) -> str:
        """문서 ID 생성"""
        # 파일 경로와 내용의 해시 기반 ID 생성
        content_hash = hashlib.md5(content.encode()).hexdigest()[:8]
        file_name = os.path.basename(file_path)
        return f"{file_name}_{content_hash}"
    
    def _create_chunks(self, content: str, metadata: Dict[str, Any], source_file: str) -> List[DocumentChunk]:
        """문서를 청크로 분할"""
        chunks = []
        
        if not content.strip():
            return chunks
        
        # 의미 단위로 분할 시도
        semantic_chunks = self._semantic_chunking(content)
        
        if semantic_chunks:
            # 의미 단위 청킹 성공
            for i, chunk_content in enumerate(semantic_chunks):
                chunk = DocumentChunk(
                    id=f"{metadata['document_id']}_chunk_{i}",
                    content=chunk_content.strip(),
                    metadata=metadata.copy(),
                    chunk_index=i,
                    total_chunks=len(semantic_chunks),
                    source_document=source_file,
                    chunk_type="semantic",
                    created_at=datetime.now().isoformat()
                )
                chunks.append(chunk)
        else:
            # 기본 청킹 (문자 수 기반)
            chunks = self._basic_chunking(content, metadata, source_file)
        
        return chunks
    
    def _semantic_chunking(self, content: str) -> List[str]:
        """의미 단위 청킹"""
        if not NLTK_AVAILABLE:
            return []
        
        try:
            # 문장 단위로 분할
            sentences = sent_tokenize(content)
            
            chunks = []
            current_chunk = ""
            
            for sentence in sentences:
                # 현재 청크에 문장 추가 시 크기 확인
                if len(current_chunk) + len(sentence) <= self.chunk_size:
                    current_chunk += sentence + " "
                else:
                    # 현재 청크가 완성되면 저장
                    if current_chunk.strip():
                        chunks.append(current_chunk.strip())
                    
                    # 새 청크 시작
                    current_chunk = sentence + " "
            
            # 마지막 청크 추가
            if current_chunk.strip():
                chunks.append(current_chunk.strip())
            
            return chunks
            
        except Exception as e:
            logging.error(f"의미 단위 청킹 실패: {e}")
            return []
    
    def _basic_chunking(self, content: str, metadata: Dict[str, Any], source_file: str) -> List[DocumentChunk]:
        """기본 청킹 (문자 수 기반)"""
        chunks = []
        
        # 단어 단위로 분할
        words = content.split()
        
        current_chunk = ""
        chunk_index = 0
        
        for word in words:
            # 현재 청크에 단어 추가 시 크기 확인
            if len(current_chunk) + len(word) + 1 <= self.chunk_size:
                current_chunk += word + " "
            else:
                # 현재 청크가 완성되면 저장
                if current_chunk.strip():
                    chunk = DocumentChunk(
                        id=f"{metadata['document_id']}_chunk_{chunk_index}",
                        content=current_chunk.strip(),
                        metadata=metadata.copy(),
                        chunk_index=chunk_index,
                        total_chunks=0,  # 나중에 업데이트
                        source_document=source_file,
                        chunk_type="basic",
                        created_at=datetime.now().isoformat()
                    )
                    chunks.append(chunk)
                    chunk_index += 1
                
                # 새 청크 시작 (겹침 고려)
                if self.chunk_overlap > 0 and current_chunk:
                    # 이전 청크의 끝 부분을 새 청크의 시작에 포함
                    overlap_text = current_chunk[-self.chunk_overlap:]
                    current_chunk = overlap_text + word + " "
                else:
                    current_chunk = word + " "
        
        # 마지막 청크 추가
        if current_chunk.strip():
            chunk = DocumentChunk(
                id=f"{metadata['document_id']}_chunk_{chunk_index}",
                content=current_chunk.strip(),
                metadata=metadata.copy(),
                chunk_index=chunk_index,
                total_chunks=chunk_index + 1,
                source_document=source_file,
                chunk_type="basic",
                created_at=datetime.now().isoformat()
            )
            chunks.append(chunk)
        
        # total_chunks 업데이트
        for chunk in chunks:
            chunk.total_chunks = len(chunks)
        
        return chunks
    
    def process_directory(self, directory_path: str, file_pattern: str = "*") -> List[ProcessingResult]:
        """디렉토리 내 모든 문서 처리"""
        import glob
        
        results = []
        file_pattern = os.path.join(directory_path, file_pattern)
        files = glob.glob(file_pattern)
        
        for file_path in files:
            if os.path.isfile(file_path):
                try:
                    result = self.process_document(file_path)
                    results.append(result)
                    logging.info(f"문서 처리 완료: {file_path} ({result.chunk_count}개 청크)")
                except Exception as e:
                    logging.error(f"문서 처리 실패: {file_path} - {e}")
        
        return results

# 사용 예시
if __name__ == "__main__":
    # 문서 프로세서 테스트
    processor = DocumentProcessor(chunk_size=500, chunk_overlap=100)
    
    # 테스트 마크다운 파일 생성
    test_content = """# 라면 수출 규정 가이드

## 중국 수출 규정

중국으로 라면을 수출할 때는 다음 규정을 준수해야 합니다.

### 1. 라벨 요구사항
- 중국어 표기 필수
- 원산지 명시
- 유통기한 표시

### 2. 식품 안전 기준
- 방부제 함량 제한
- 미생물 기준 준수
- 알레르기 정보 표시

## 미국 수출 규정

미국 FDA 기준에 따른 라벨 요구사항입니다.

### 1. 영양성분표
- 필수 영양 정보
- 서빙 사이즈
- 일일 영양 기준치

### 2. 알레르기 표시
- 9대 알레르기 성분
- 강조 표시 필수
"""
    
    test_file = "test_document.md"
    with open(test_file, 'w', encoding='utf-8') as f:
        f.write(test_content)
    
    try:
        # 문서 처리
        result = processor.process_document(test_file)
        print(f"문서 처리 완료: {result.chunk_count}개 청크")
        print(f"처리 시간: {result.processing_time:.2f}초")
        
        # 청크 내용 출력
        for i, chunk in enumerate(result.chunks):
            print(f"\n--- 청크 {i+1} ---")
            print(f"ID: {chunk.id}")
            print(f"타입: {chunk.chunk_type}")
            print(f"내용: {chunk.content[:100]}...")
        
        # 테스트 파일 정리
        os.remove(test_file)
        
    except Exception as e:
        print(f"테스트 실패: {e}")
        if os.path.exists(test_file):
            os.remove(test_file)
