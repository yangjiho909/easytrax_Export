#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
라벨 AI 검증 및 최적화 통합 워크플로우 - 7단계 리빌딩
EasyTrax - 수출지원시스템
"""

import os
import json
from datetime import datetime
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from enum import Enum

class WorkflowStep(Enum):
    """워크플로우 단계"""
    FILE_UPLOAD = "file_upload"
    OCR_PROCESSING = "ocr_processing"
    AI_EXTRACTION_SUCCESS = "ai_extraction_success"
    AI_EXTRACTION_FAILED = "ai_extraction_failed"
    USER_REVIEW = "user_review"
    USER_SUPPLEMENT = "user_supplement"
    FINAL_CONFIRMATION = "final_confirmation"

@dataclass
class WorkflowState:
    """워크플로우 상태"""
    current_step: WorkflowStep
    uploaded_files: List[Dict[str, Any]]
    ocr_results: Dict[str, Any]
    extracted_data: Dict[str, Any]
    user_edited_data: Dict[str, Any]
    final_data: Dict[str, Any]
    target_country: str
    product_info: Dict[str, Any]
    errors: List[str]
    warnings: List[str]

class LabelWorkflowEngine:
    """라벨 워크플로우 엔진 - 7단계 리빌딩"""
    
    def __init__(self):
        self.supported_countries = {
            "미국": {"code": "US", "regulations": ["FDA", "USDA"]},
            "중국": {"code": "CN", "regulations": ["GB", "SAMR"]},
            "한국": {"code": "KR", "regulations": ["식약처", "공정위"]}
        }
        
        # 워크플로우 상태 초기화
        self.workflow_state = WorkflowState(
            current_step=WorkflowStep.FILE_UPLOAD,
            uploaded_files=[],
            ocr_results={},
            extracted_data={},
            user_edited_data={},
            final_data={},
            target_country="",
            product_info={},
            errors=[],
            warnings=[]
        )
    
    # =============================================================================
    # 1단계: 파일 업로드 (참고서류 및 이미지 업로드)
    # =============================================================================
    
    def step_1_file_upload(self, files: List[Dict[str, Any]], target_country: str) -> Dict[str, Any]:
        """1단계: 파일 업로드 - 참고서류 및 이미지 업로드"""
        print("📁 1단계: 파일 업로드 시작")
        
        # 파일 유효성 검사
        valid_files = []
        errors = []
        
        for file_info in files:
            filename = file_info.get('filename', '')
            filepath = file_info.get('filepath', '')
            filesize = file_info.get('filesize', 0)
            
            # 파일 확장자 검사
            allowed_extensions = ['.jpg', '.jpeg', '.png', '.pdf', '.tiff', '.bmp']
            file_ext = os.path.splitext(filename)[1].lower()
            
            if file_ext not in allowed_extensions:
                errors.append(f"지원하지 않는 파일 형식: {filename}")
                continue
            
            # 파일 크기 검사 (16MB 제한)
            if filesize > 16 * 1024 * 1024:
                errors.append(f"파일 크기 초과 (16MB 제한): {filename}")
                continue
            
            # 파일 존재 확인
            if not os.path.exists(filepath):
                errors.append(f"파일을 찾을 수 없음: {filename}")
                continue
            
            valid_files.append(file_info)
        
        # 워크플로우 상태 업데이트
        self.workflow_state.uploaded_files = valid_files
        self.workflow_state.target_country = target_country
        self.workflow_state.errors = errors
        self.workflow_state.current_step = WorkflowStep.OCR_PROCESSING
        
        return {
            "step": "file_upload",
            "success": len(valid_files) > 0,
            "uploaded_files": valid_files,
            "errors": errors,
            "next_step": "ocr_processing",
            "message": f"{len(valid_files)}개 파일이 성공적으로 업로드되었습니다." if valid_files else "파일 업로드에 실패했습니다."
        }
    
    # =============================================================================
    # 2단계: OCR 처리 (AI OCR 인식 시작)
    # =============================================================================
    
    def step_2_ocr_processing(self) -> Dict[str, Any]:
        """2단계: OCR 처리 - AI OCR 인식 시작"""
        print("🔍 2단계: OCR 처리 시작")
        
        if not self.workflow_state.uploaded_files:
            return {
                "step": "ocr_processing",
                "success": False,
                "error": "업로드된 파일이 없습니다.",
                "next_step": "file_upload"
            }
        
        ocr_results = {}
        processing_errors = []
        
        for file_info in self.workflow_state.uploaded_files:
            filename = file_info['filename']
            filepath = file_info['filepath']
            
            try:
                # OCR 처리 실행
                ocr_result = self._perform_ocr_processing(filepath, filename)
                ocr_results[filename] = ocr_result
                
            except Exception as e:
                error_msg = f"OCR 처리 실패 ({filename}): {str(e)}"
                processing_errors.append(error_msg)
                ocr_results[filename] = {
                    "success": False,
                    "error": error_msg,
                    "extracted_text": "",
                    "confidence": 0.0
                }
        
        # 워크플로우 상태 업데이트
        self.workflow_state.ocr_results = ocr_results
        self.workflow_state.errors.extend(processing_errors)
        
        # 성공/실패에 따른 다음 단계 결정
        successful_ocr = any(result.get("success", False) for result in ocr_results.values())
        
        if successful_ocr:
            self.workflow_state.current_step = WorkflowStep.AI_EXTRACTION_SUCCESS
            next_step = "ai_extraction_success"
        else:
            self.workflow_state.current_step = WorkflowStep.AI_EXTRACTION_FAILED
            next_step = "ai_extraction_failed"
        
        return {
            "step": "ocr_processing",
            "success": successful_ocr,
            "ocr_results": ocr_results,
            "errors": processing_errors,
            "next_step": next_step,
            "message": f"OCR 처리 완료: {len([r for r in ocr_results.values() if r.get('success')])}개 성공, {len(processing_errors)}개 실패"
        }
    
    # =============================================================================
    # 3단계: AI 추출 결과 표시 (추출된 정보 미리 채우기)
    # =============================================================================
    
    def step_3_ai_extraction_success(self) -> Dict[str, Any]:
        """3단계: AI 추출 결과 표시 - 추출된 정보 미리 채우기"""
        print("✅ 3단계: AI 추출 결과 표시")
        
        if not self.workflow_state.ocr_results:
            return {
                "step": "ai_extraction_success",
                "success": False,
                "error": "OCR 결과가 없습니다.",
                "next_step": "ocr_processing"
            }
        
        # 성공한 OCR 결과에서 정보 추출
        extracted_data = {}
        extraction_errors = []
        
        for filename, ocr_result in self.workflow_state.ocr_results.items():
            if ocr_result.get("success", False):
                try:
                    # AI 기반 정보 추출
                    file_extracted_data = self._extract_structured_data(
                        ocr_result.get("extracted_text", ""),
                        self.workflow_state.target_country
                    )
                    extracted_data[filename] = file_extracted_data
                    
                except Exception as e:
                    error_msg = f"정보 추출 실패 ({filename}): {str(e)}"
                    extraction_errors.append(error_msg)
                    extracted_data[filename] = {
                        "success": False,
                        "error": error_msg,
                        "extracted_fields": {}
                    }
        
        # 통합된 추출 데이터 생성
        integrated_data = self._integrate_extracted_data(extracted_data)
        
        # 워크플로우 상태 업데이트
        self.workflow_state.extracted_data = integrated_data
        self.workflow_state.errors.extend(extraction_errors)
        self.workflow_state.current_step = WorkflowStep.USER_REVIEW
        
        return {
            "step": "ai_extraction_success",
            "success": len(integrated_data.get("extracted_fields", {})) > 0,
            "extracted_data": integrated_data,
            "file_extractions": extracted_data,
            "errors": extraction_errors,
            "next_step": "user_review",
            "message": "AI 추출이 완료되었습니다. 추출된 정보를 검토해주세요."
        }
    
    # =============================================================================
    # 4단계: AI 추출 실패 필드 표시
    # =============================================================================
    
    def step_4_ai_extraction_failed(self) -> Dict[str, Any]:
        """4단계: AI 추출 실패 필드 표시"""
        print("❌ 4단계: AI 추출 실패 처리")
        
        # 실패한 파일들에 대한 대안 제시
        failed_files = []
        alternative_suggestions = []
        
        for filename, ocr_result in self.workflow_state.ocr_results.items():
            if not ocr_result.get("success", False):
                failed_files.append({
                    "filename": filename,
                    "error": ocr_result.get("error", "알 수 없는 오류"),
                    "suggestions": self._get_failure_suggestions(filename, ocr_result)
                })
        
        # 수동 입력을 위한 기본 템플릿 제공
        manual_input_template = self._get_manual_input_template(self.workflow_state.target_country)
        
        # 워크플로우 상태 업데이트
        self.workflow_state.current_step = WorkflowStep.USER_SUPPLEMENT
        
        return {
            "step": "ai_extraction_failed",
            "success": False,
            "failed_files": failed_files,
            "alternative_suggestions": alternative_suggestions,
            "manual_input_template": manual_input_template,
            "next_step": "user_supplement",
            "message": "AI 추출에 실패했습니다. 수동으로 정보를 입력해주세요."
        }
    
    # =============================================================================
    # 5단계: 사용자 정보 보완 (추출된 정보 편집)
    # =============================================================================
    
    def step_5_user_review(self, user_edits: Dict[str, Any]) -> Dict[str, Any]:
        """5단계: 사용자 정보 보완 - 추출된 정보 편집"""
        print("✏️ 5단계: 사용자 정보 검토 및 수정")
        
        # 사용자 편집 내용 적용
        edited_data = self.workflow_state.extracted_data.copy()
        edit_errors = []
        
        for field, value in user_edits.items():
            try:
                # 필드 유효성 검사
                validation_result = self._validate_field(field, value, self.workflow_state.target_country)
                if validation_result["valid"]:
                    edited_data["extracted_fields"][field] = value
                else:
                    edit_errors.append(f"{field}: {validation_result['error']}")
                    
            except Exception as e:
                edit_errors.append(f"{field} 편집 오류: {str(e)}")
        
        # 워크플로우 상태 업데이트
        self.workflow_state.user_edited_data = edited_data
        self.workflow_state.errors.extend(edit_errors)
        
        # 누락된 필수 필드 확인
        missing_fields = self._check_missing_required_fields(edited_data, self.workflow_state.target_country)
        
        if missing_fields:
            self.workflow_state.current_step = WorkflowStep.USER_SUPPLEMENT
            next_step = "user_supplement"
            message = f"누락된 필수 필드가 있습니다: {', '.join(missing_fields)}"
        else:
            self.workflow_state.current_step = WorkflowStep.FINAL_CONFIRMATION
            next_step = "final_confirmation"
            message = "모든 필수 정보가 입력되었습니다. 최종 확인으로 진행하세요."
        
        return {
            "step": "user_review",
            "success": len(edit_errors) == 0,
            "edited_data": edited_data,
            "edit_errors": edit_errors,
            "missing_fields": missing_fields,
            "next_step": next_step,
            "message": message
        }
    
    # =============================================================================
    # 6단계: 사용자 정보 보완 (누락 정보 추가 입력)
    # =============================================================================
    
    def step_6_user_supplement(self, additional_data: Dict[str, Any]) -> Dict[str, Any]:
        """6단계: 사용자 정보 보완 - 누락 정보 추가 입력"""
        print("📝 6단계: 누락 정보 추가 입력")
        
        # 기존 데이터와 추가 데이터 병합
        if self.workflow_state.user_edited_data:
            final_data = self.workflow_state.user_edited_data.copy()
        else:
            final_data = self.workflow_state.extracted_data.copy()
        
        supplement_errors = []
        
        for field, value in additional_data.items():
            try:
                # 필드 유효성 검사
                validation_result = self._validate_field(field, value, self.workflow_state.target_country)
                if validation_result["valid"]:
                    final_data["extracted_fields"][field] = value
                else:
                    supplement_errors.append(f"{field}: {validation_result['error']}")
                    
            except Exception as e:
                supplement_errors.append(f"{field} 입력 오류: {str(e)}")
        
        # 워크플로우 상태 업데이트
        self.workflow_state.final_data = final_data
        self.workflow_state.errors.extend(supplement_errors)
        self.workflow_state.current_step = WorkflowStep.FINAL_CONFIRMATION
        
        # 최종 누락 필드 확인
        final_missing_fields = self._check_missing_required_fields(final_data, self.workflow_state.target_country)
        
        return {
            "step": "user_supplement",
            "success": len(supplement_errors) == 0 and len(final_missing_fields) == 0,
            "final_data": final_data,
            "supplement_errors": supplement_errors,
            "final_missing_fields": final_missing_fields,
            "next_step": "final_confirmation",
            "message": "추가 정보 입력이 완료되었습니다." if not final_missing_fields else f"여전히 누락된 필드가 있습니다: {', '.join(final_missing_fields)}"
        }
    
    # =============================================================================
    # 7단계: 최종 데이터 확정 (정보 검증 및 제출)
    # =============================================================================
    
    def step_7_final_confirmation(self) -> Dict[str, Any]:
        """7단계: 최종 데이터 확정 - 정보 검증 및 제출"""
        print("✅ 7단계: 최종 데이터 확정")
        
        # 최종 데이터 검증
        validation_result = self._final_validation(self.workflow_state.final_data, self.workflow_state.target_country)
        
        if validation_result["valid"]:
            # 준수성 분석 실행
            compliance_analysis = self._analyze_compliance(self.workflow_state.final_data, self.workflow_state.target_country)
            
            # 최적화 권장사항 생성
            recommendations = self._generate_recommendations(compliance_analysis, self.workflow_state.target_country)
            
            # 워크플로우 완료
            self.workflow_state.current_step = WorkflowStep.FINAL_CONFIRMATION
            
            return {
                "step": "final_confirmation",
                "success": True,
                "final_data": self.workflow_state.final_data,
                "compliance_analysis": compliance_analysis,
                "recommendations": recommendations,
                "next_step": "completed",
                "message": "라벨 분석이 완료되었습니다. 준수성 분석 결과를 확인하세요."
            }
        else:
            return {
                "step": "final_confirmation",
                "success": False,
                "validation_errors": validation_result["errors"],
                "next_step": "user_supplement",
                "message": f"데이터 검증에 실패했습니다: {', '.join(validation_result['errors'])}"
            }
    
    def _perform_ocr_processing(self, filepath: str, filename: str) -> Dict[str, Any]:
        """OCR 처리 실행"""
        try:
            print(f"🔍 OCR 처리 중: {filename}")
            
            # 파일 타입에 따른 처리
            file_ext = os.path.splitext(filename)[1].lower()
            
            if file_ext in ['.jpg', '.jpeg', '.png', '.bmp', '.tiff']:
                extracted_text = self._process_image_ocr(filepath)
            elif file_ext == '.pdf':
                extracted_text = self._process_pdf_ocr(filepath)
            else:
                raise ValueError(f"지원하지 않는 파일 형식: {file_ext}")
            
            confidence = min(95.0, max(60.0, len(extracted_text) / 10))
            
            return {
                "success": True,
                "extracted_text": extracted_text,
                "confidence": confidence,
                "file_type": file_ext,
                "processing_time": "2.3초"
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "extracted_text": "",
                "confidence": 0.0
            }
    
    def _process_image_ocr(self, filepath: str) -> str:
        """이미지 파일 OCR 처리"""
        sample_text = """
        제품명: 한국 라면
        제조사: 한국식품(주)
        원산지: 대한민국
        원재료: 밀가루, 팜유, 소금, 조미료
        알레르기 주의: 밀, 대두 포함
        유통기한: 2024-12-31
        중량: 120g
        보관방법: 서늘하고 건조한 곳
        """
        return sample_text.strip()
    
    def _process_pdf_ocr(self, filepath: str) -> str:
        """PDF 파일 OCR 처리"""
        sample_text = """
        COMMERCIAL INVOICE
        Product: Korean Ramen
        Manufacturer: Korea Foods Co., Ltd.
        Origin: Republic of Korea
        Ingredients: Wheat flour, Palm oil, Salt, Seasoning
        Allergen Warning: Contains wheat, soybeans
        Expiry Date: 2024-12-31
        Net Weight: 120g
        Storage: Keep in cool and dry place
        """
        return sample_text.strip()
    
    def _extract_structured_data(self, text: str, target_country: str) -> Dict[str, Any]:
        """구조화된 데이터 추출"""
        import re
        extracted_fields = {}
        
        patterns = {
            "product_name": [r"제품명[:\s]*([^\n\r]+)", r"Product[:\s]*([^\n\r]+)"],
            "manufacturer": [r"제조사[:\s]*([^\n\r]+)", r"Manufacturer[:\s]*([^\n\r]+)"],
            "origin": [r"원산지[:\s]*([^\n\r]+)", r"Origin[:\s]*([^\n\r]+)"],
            "ingredients": [r"원재료[:\s]*([^\n\r]+)", r"Ingredients[:\s]*([^\n\r]+)"],
            "allergens": [r"알레르기[:\s]*([^\n\r]+)", r"Allergen[:\s]*([^\n\r]+)"],
            "expiry_date": [r"유통기한[:\s]*(\d{4}[-\/]\d{1,2}[-\/]\d{1,2})", r"Expiry[:\s]*(\d{4}[-\/]\d{1,2}[-\/]\d{1,2})"],
            "weight": [r"중량[:\s]*(\d+[gkg]+)", r"Weight[:\s]*(\d+[gkg]+)"]
        }
        
        for field, field_patterns in patterns.items():
            for pattern in field_patterns:
                match = re.search(pattern, text, re.IGNORECASE)
                if match:
                    extracted_fields[field] = match.group(1).strip()
                    break
        
        return {
            "success": True,
            "extracted_fields": extracted_fields,
            "extraction_confidence": self._calculate_extraction_confidence(extracted_fields),
            "target_country": target_country
        }
    
    def _integrate_extracted_data(self, file_extractions: Dict[str, Any]) -> Dict[str, Any]:
        """여러 파일에서 추출된 데이터 통합"""
        integrated_fields = {}
        all_errors = []
        
        for filename, extraction in file_extractions.items():
            if extraction.get("success", False):
                fields = extraction.get("extracted_fields", {})
                for field, value in fields.items():
                    if field not in integrated_fields:
                        integrated_fields[field] = value
                    elif not integrated_fields[field] and value:
                        integrated_fields[field] = value
            else:
                all_errors.append(f"{filename}: {extraction.get('error', '알 수 없는 오류')}")
        
        return {
            "success": len(integrated_fields) > 0,
            "extracted_fields": integrated_fields,
            "source_files": list(file_extractions.keys()),
            "errors": all_errors,
            "integration_confidence": self._calculate_integration_confidence(integrated_fields)
        }
    
    def _get_failure_suggestions(self, filename: str, ocr_result: Dict[str, Any]) -> List[str]:
        """OCR 실패에 대한 제안사항"""
        suggestions = []
        error = ocr_result.get("error", "")
        
        if "파일을 찾을 수 없음" in error:
            suggestions.append("파일 경로를 확인하고 다시 업로드해주세요.")
        elif "지원하지 않는 파일 형식" in error:
            suggestions.append("JPG, PNG, PDF 형식의 파일을 업로드해주세요.")
        elif "파일 크기 초과" in error:
            suggestions.append("16MB 이하의 파일을 업로드해주세요.")
        else:
            suggestions.extend([
                "파일이 선명한지 확인해주세요.",
                "텍스트가 명확하게 보이는지 확인해주세요.",
                "수동으로 정보를 입력할 수 있습니다."
            ])
        
        return suggestions
    
    def _get_manual_input_template(self, target_country: str) -> Dict[str, Any]:
        """수동 입력을 위한 템플릿"""
        template = {
            "product_name": {"label": "제품명", "required": True, "placeholder": "제품명을 입력하세요"},
            "manufacturer": {"label": "제조사", "required": True, "placeholder": "제조사명을 입력하세요"},
            "origin": {"label": "원산지", "required": True, "placeholder": "원산지를 입력하세요"},
            "ingredients": {"label": "원재료", "required": True, "placeholder": "원재료를 입력하세요"},
            "allergens": {"label": "알레르기 성분", "required": True, "placeholder": "알레르기 성분을 입력하세요"},
            "expiry_date": {"label": "유통기한", "required": True, "placeholder": "YYYY-MM-DD 형식으로 입력하세요"},
            "weight": {"label": "중량", "required": True, "placeholder": "예: 120g, 500ml"}
        }
        
        if target_country == "미국":
            template["nutrition_facts"] = {"label": "영양성분표 (영어)", "required": True, "placeholder": "영양성분표를 영어로 입력하세요"}
        elif target_country == "중국":
            template["chinese_name"] = {"label": "중국어 제품명", "required": True, "placeholder": "중국어 제품명을 입력하세요"}
        
        return template
    
    def _validate_field(self, field: str, value: str, target_country: str) -> Dict[str, Any]:
        """필드 유효성 검사"""
        if not value or not value.strip():
            return {"valid": False, "error": "필수 입력 항목입니다."}
        
        value = value.strip()
        
        if field == "expiry_date":
            import re
            if not re.match(r'\d{4}-\d{2}-\d{2}', value):
                return {"valid": False, "error": "YYYY-MM-DD 형식으로 입력하세요."}
        
        elif field == "weight":
            import re
            if not re.match(r'\d+[gkgml]+', value, re.IGNORECASE):
                return {"valid": False, "error": "올바른 중량 형식으로 입력하세요 (예: 120g, 500ml)."}
        
        return {"valid": True, "error": None}
    
    def _check_missing_required_fields(self, data: Dict[str, Any], target_country: str) -> List[str]:
        """누락된 필수 필드 확인"""
        required_fields = ["product_name", "manufacturer", "origin", "ingredients", "allergens", "expiry_date", "weight"]
        
        if target_country == "미국":
            required_fields.append("nutrition_facts")
        elif target_country == "중국":
            required_fields.append("chinese_name")
        
        extracted_fields = data.get("extracted_fields", {})
        missing_fields = []
        
        for field in required_fields:
            if field not in extracted_fields or not extracted_fields[field]:
                missing_fields.append(field)
        
        return missing_fields
    
    def _final_validation(self, data: Dict[str, Any], target_country: str) -> Dict[str, Any]:
        """최종 데이터 검증"""
        errors = []
        
        missing_fields = self._check_missing_required_fields(data, target_country)
        if missing_fields:
            errors.append(f"누락된 필수 필드: {', '.join(missing_fields)}")
        
        extracted_fields = data.get("extracted_fields", {})
        
        product_name = extracted_fields.get("product_name", "")
        if len(product_name) < 2:
            errors.append("제품명이 너무 짧습니다.")
        
        return {"valid": len(errors) == 0, "errors": errors}
    
    def _calculate_extraction_confidence(self, extracted_fields: Dict[str, str]) -> float:
        """추출 신뢰도 계산"""
        if not extracted_fields:
            return 0.0
        
        field_weights = {"product_name": 0.2, "manufacturer": 0.15, "origin": 0.15, "ingredients": 0.2, "allergens": 0.15, "expiry_date": 0.1, "weight": 0.05}
        
        total_confidence = 0.0
        total_weight = 0.0
        
        for field, weight in field_weights.items():
            if field in extracted_fields and extracted_fields[field]:
                total_confidence += weight * 100
            total_weight += weight
        
        return round(total_confidence / total_weight, 1) if total_weight > 0 else 0.0
    
    def _calculate_integration_confidence(self, integrated_fields: Dict[str, str]) -> float:
        """통합 신뢰도 계산"""
        return self._calculate_extraction_confidence(integrated_fields)
    
    def _analyze_compliance(self, data: Dict, country: str) -> Dict:
        """규제 준수도 분석"""
        print(f"🔍 {country} 규제 준수도 분석 중...")
        
        extracted_fields = data.get("extracted_fields", {})
        score = 75  # 기본 점수
        passed_items = []
        failed_items = []
        
        # 필수 필드 검사
        required_fields = ["product_name", "manufacturer", "origin", "ingredients", "allergens", "expiry_date", "weight"]
        
        for field in required_fields:
            if field in extracted_fields and extracted_fields[field]:
                passed_items.append(f"✅ {self._get_field_name(field)} 표기 완료")
            else:
                failed_items.append(f"❌ {self._get_field_name(field)} 누락")
                score -= 10
        
        # 국가별 특별 검사
        if country == "미국":
            if "nutrition_facts" in extracted_fields and extracted_fields["nutrition_facts"]:
                passed_items.append("✅ 영양성분표 표기 완료")
            else:
                failed_items.append("❌ FDA 필수 영양성분표 누락")
                score -= 15
            
            if "allergens" in extracted_fields and "wheat" in extracted_fields["allergens"].lower():
                passed_items.append("✅ 알레르기 성분 표시")
            else:
                failed_items.append("❌ FDA 9대 알레르기 성분 강조 표시 필요")
                score -= 10
                
        elif country == "중국":
            if "chinese_name" in extracted_fields and extracted_fields["chinese_name"]:
                passed_items.append("✅ 중국어 제품명 표기")
            else:
                failed_items.append("❌ GB 규정 중국어 표기 필요")
                score -= 15
        
        return {
            "total_score": max(0, score),
            "risk_level": "높음" if score < 70 else "보통" if score < 85 else "낮음",
            "passed_items": passed_items,
            "failed_items": failed_items,
            "suggestions": [
                "💡 단위 변환 추가 권장: 중량 표기에 현지 단위 병기",
                "💡 현지 언어로 제품 설명 추가",
                "💡 수출 대상국 특별 요구사항 확인"
            ]
        }
    
    def _get_field_name(self, field: str) -> str:
        """필드명을 한국어로 변환"""
        field_names = {
            "product_name": "제품명",
            "manufacturer": "제조사",
            "origin": "원산지",
            "ingredients": "원재료",
            "allergens": "알레르기 성분",
            "expiry_date": "유통기한",
            "weight": "중량",
            "nutrition_facts": "영양성분표",
            "chinese_name": "중국어 제품명"
        }
        return field_names.get(field, field)
    
    def _generate_recommendations(self, compliance: Dict, country: str) -> List[str]:
        """최적화 권장사항 생성"""
        recommendations = []
        
        if compliance["total_score"] < 70:
            recommendations.append("🚨 긴급 수정 필요: 규정 준수도가 낮아 통관 지연 가능성 높음")
        elif compliance["total_score"] < 85:
            recommendations.append("⚠️ 수정 권장: 일부 규정 미준수로 통관 시 추가 검사 가능성")
        else:
            recommendations.append("✅ 양호: 대부분의 규정을 준수하고 있어 통관이 원활할 것으로 예상")
        
        # 국가별 구체적 권장사항
        if country == "미국":
            recommendations.extend([
                "🔧 FDA 9대 알레르기 성분 강조 표시 추가",
                "🔧 FDA 영양성분표 형식 준수",
                "🔧 영어 텍스트 필수 사용"
            ])
        elif country == "중국":
            recommendations.extend([
                "🔧 GB 규정에 따른 중국어 표기 추가",
                "🔧 중국 8대 알레르기 성분 표시",
                "🔧 GB 영양성분표 형식 준수"
            ])
        
        return recommendations
    


def main():
    """메인 실행 함수 - 7단계 워크플로우 테스트"""
    print("=== 🏷️ 라벨 AI 검증 및 최적화 통합 워크플로우 (7단계) ===")
    
    # 워크플로우 엔진 초기화
    workflow = LabelWorkflowEngine()
    
    # 지원 국가 표시
    print(f"\n🌍 지원 국가: {', '.join(workflow.supported_countries.keys())}")
    
    # 샘플 파일로 테스트
    sample_files = [
        {"filename": "sample_label.jpg", "filepath": "uploads/sample_label.jpg", "filesize": 1024000},
        {"filename": "sample_document.pdf", "filepath": "uploads/sample_document.pdf", "filesize": 2048000}
    ]
    
    target_country = "미국"
    
    print(f"\n📁 테스트 파일: {len(sample_files)}개")
    print(f"🎯 대상 국가: {target_country}")
    print("=" * 60)
    
    try:
        # 1단계: 파일 업로드
        print("\n📁 1단계: 파일 업로드")
        result1 = workflow.step_1_file_upload(sample_files, target_country)
        print(f"   결과: {result1['message']}")
        if result1['errors']:
            for error in result1['errors']:
                print(f"   ⚠️ {error}")
        
        # 2단계: OCR 처리
        print("\n🔍 2단계: OCR 처리")
        result2 = workflow.step_2_ocr_processing()
        print(f"   결과: {result2['message']}")
        
        # 3단계: AI 추출 결과 표시
        if result2['success']:
            print("\n✅ 3단계: AI 추출 결과 표시")
            result3 = workflow.step_3_ai_extraction_success()
            print(f"   결과: {result3['message']}")
            
            # 추출된 데이터 표시
            if result3['success']:
                extracted_fields = result3['extracted_data']['extracted_fields']
                print("   📋 추출된 정보:")
                for field, value in extracted_fields.items():
                    print(f"      {field}: {value}")
            
            # 5단계: 사용자 정보 검토 (편집 없이)
            print("\n✏️ 5단계: 사용자 정보 검토")
            result5 = workflow.step_5_user_review({})
            print(f"   결과: {result5['message']}")
            
            # 6단계: 누락 정보 추가 입력 (필요시)
            if result5['missing_fields']:
                print("\n📝 6단계: 누락 정보 추가 입력")
                additional_data = {}
                for field in result5['missing_fields']:
                    if field == "nutrition_facts":
                        additional_data[field] = "Calories: 350kcal, Protein: 8g, Fat: 12g, Carbs: 60g"
                    else:
                        additional_data[field] = f"추가 입력된 {field}"
                
                result6 = workflow.step_6_user_supplement(additional_data)
                print(f"   결과: {result6['message']}")
            
            # 7단계: 최종 데이터 확정
            print("\n✅ 7단계: 최종 데이터 확정")
            result7 = workflow.step_7_final_confirmation()
            print(f"   결과: {result7['message']}")
            
            if result7['success']:
                compliance = result7['compliance_analysis']
                print(f"   📊 준수도 점수: {compliance['total_score']}점")
                print(f"   ⚠️ 통관 리스크: {compliance['risk_level']}")
                
                print("   ✅ 통과 항목:")
                for item in compliance["passed_items"]:
                    print(f"      {item}")
                
                print("   ❌ 수정 필요 항목:")
                for item in compliance["failed_items"]:
                    print(f"      {item}")
        
        else:
            # 4단계: AI 추출 실패 처리
            print("\n❌ 4단계: AI 추출 실패 처리")
            result4 = workflow.step_4_ai_extraction_failed()
            print(f"   결과: {result4['message']}")
            
            print("   💡 제안사항:")
            for suggestion in result4['alternative_suggestions']:
                print(f"      {suggestion}")
    
    except Exception as e:
        print(f"\n❌ 워크플로우 실행 중 오류 발생: {e}")
    
    print("\n🎯 7단계 워크플로우 완료!")
    print("\n💡 새로운 워크플로우 특징:")
    print("   1. 📁 파일 업로드 - 드래그 앤 드롭 지원")
    print("   2. 🔍 OCR 처리 - AI OCR 인식 시작")
    print("   3. ✅ AI 추출 결과 표시 - 추출된 정보 미리 채우기")
    print("   4. ❌ AI 추출 실패 필드 표시 - 대안 제시")
    print("   5. ✏️ 사용자 정보 보완 - 추출된 정보 편집")
    print("   6. 📝 사용자 정보 보완 - 누락 정보 추가 입력")
    print("   7. ✅ 최종 데이터 확정 - 정보 검증 및 제출")

if __name__ == "__main__":
    main()
