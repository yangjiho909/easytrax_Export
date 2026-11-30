#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
향상된 템플릿 PDF 생성기
새로운 빈 템플릿을 사용하여 PDF 생성
"""

import fitz  # PyMuPDF
import os
import json
from datetime import datetime
from typing import Dict, Any

class EnhancedTemplatePDFGenerator:
    def __init__(self):
        self.template_dir = "02_label_document/uploaded_templates"
        
        # 새로운 빈 템플릿 파일 경로
        self.template_files = {
            "상업송장": "상업송장 빈 템플릿.pdf",
            "포장명세서": "포장명세서 빈 템플릿.pdf"
        }
        
        # 좌표 매핑 파일
        self.coordinate_files = {
            "상업송장": "상업송장 좌표 반영.json",
            "포장명세서": "포장명세서 좌표 반영.json"
        }
    
    def map_data_to_new_templates(self, doc_type: str, data: Dict[str, Any]) -> Dict[str, str]:
        """새로운 템플릿에 데이터 매핑 - 영어 필드명 사용"""
        timestamp = datetime.now()
        invoice_number = f"INV-{timestamp.strftime('%Y%m%d%H%M%S')}"
        package_number = f"PKG-{timestamp.strftime('%Y%m%d%H%M%S')}"
        
        company_info = data.get('company_info', {})
        buyer_info = data.get('buyer_info', {})
        product_info = data.get('product_info', {})
        transport_info = data.get('transport_info', {})
        payment_info = data.get('payment_info', {})
        packing_details = data.get('packing_details', {})
        
        if doc_type == "상업송장":
            return {
                # 정확한 필드명으로 매핑 (기존 템플릿 분석 결과 기반)
                "Invoice No. and date": f"{invoice_number} {timestamp.strftime('%Y-%m-%d')}",
                "L/C No. and date": f"LC-{timestamp.strftime('%Y%m%d')} {timestamp.strftime('%Y-%m-%d')}",
                "Shipper/Seller": company_info.get('name', ''),
                "Consignee": buyer_info.get('name', ''),
                "Buyer(if other than consignee)": buyer_info.get('name', ''),
                "Departure date": timestamp.strftime('%Y-%m-%d'),
                "Vessel/flight": transport_info.get('vessel_name', ''),
                "From": transport_info.get('port_of_departure', ''),
                "To": transport_info.get('port_of_arrival', ''),
                "Terms of delivery and payment": f"{transport_info.get('mode', '')} {payment_info.get('method', '')}",
                "Shipping Marks": packing_details.get('marks', ''),
                "No.&kind of": str(packing_details.get('total_packages', 0)),  # 정확한 필드명
                "packages": str(packing_details.get('total_packages', 0)),  # 정확한 필드명
                "Goods": product_info.get('name', ''),  # 정확한 필드명
                "description": product_info.get('name', ''),  # 정확한 필드명
                "Quantity": str(product_info.get('quantity', 0)),
                "Unit price": f"${product_info.get('unit_price', 0)}",
                "Amount": f"${product_info.get('quantity', 0) * product_info.get('unit_price', 0)}"
            }
        
        elif doc_type == "포장명세서":
            return {
                # 정확한 필드명으로 매핑 (기존 템플릿 분석 결과 기반)
                "Invoice No. and date": f"{invoice_number} {timestamp.strftime('%Y-%m-%d')}",
                "Seller": company_info.get('name', ''),
                "Consignee": buyer_info.get('name', ''),
                "Buyer(if other than consignee)": buyer_info.get('name', ''),
                "Departure date": timestamp.strftime('%Y-%m-%d'),
                "Vessel/flight": transport_info.get('vessel_name', ''),
                "From": transport_info.get('port_of_departure', ''),
                "To": transport_info.get('port_of_arrival', ''),
                "Shipping Marks": packing_details.get('marks', ''),
                "No.&kind of": str(packing_details.get('total_packages', 0)),  # 정확한 필드명
                "packages": str(packing_details.get('total_packages', 0)),  # 정확한 필드명
                "Goods": product_info.get('name', ''),  # 정확한 필드명
                "description": product_info.get('name', ''),  # 정확한 필드명
                "Quantity": str(product_info.get('quantity', 0)),  # 정확한 필드명
                "or net": str(product_info.get('quantity', 0)),  # 정확한 필드명
                "weight": str(product_info.get('quantity', 0)),  # 정확한 필드명
                "Gross": f"{packing_details.get('total_weight', 0)} kg",  # 정확한 필드명
                "Weight": f"{packing_details.get('total_weight', 0)} kg",  # 정확한 필드명
                "Measurement": f"{packing_details.get('total_volume', 0)} m³"
            }
        
        return {}
    
    def find_text_positions(self, doc, search_texts):
        """PDF에서 텍스트 위치 찾기"""
        positions = {}
        
        for page_num in range(len(doc)):
            page = doc[page_num]
            text_instances = page.get_text("dict")
            
            for block in text_instances["blocks"]:
                if "lines" in block:
                    for line in block["lines"]:
                        for span in line["spans"]:
                            text = span["text"]
                            for search_text in search_texts:
                                if search_text in text:
                                    # 텍스트 위치 정보 저장
                                    rect = span["bbox"]
                                    positions[search_text] = {
                                        'page': page_num,
                                        'rect': rect,
                                        'text': text,
                                        'font_size': span.get('size', 12)
                                    }
        
        return positions
    
    def load_coordinate_mapping(self, doc_type: str):
        """JSON 파일에서 좌표 매핑 로드"""
        try:
            coordinate_filename = self.coordinate_files.get(doc_type)
            if not coordinate_filename:
                return {}
            
            coordinate_path = os.path.join(self.template_dir, coordinate_filename)
            if not os.path.exists(coordinate_path):
                print(f"⚠️ 좌표 파일을 찾을 수 없음: {coordinate_path}")
                return {}
            
            with open(coordinate_path, 'r', encoding='utf-8') as f:
                coordinates = json.load(f)
                print(f"좌표 매핑 로드 성공: {len(coordinates)}개 필드")
                return coordinates
                
        except Exception as e:
            print(f"좌표 매핑 로드 오류: {str(e)}")
            return {}

    def fill_template_with_coordinates(self, template_path: str, mapped_data: Dict[str, str], coordinates: Dict, output_path: str):
        """좌표를 사용해 템플릿에 데이터 채우기"""
        try:
            # 템플릿 PDF 열기
            doc = fitz.open(template_path)
            
            if len(doc) == 0:
                print(f"❌ PDF 페이지가 없습니다: {template_path}")
                return False
            
            page = doc[0]  # 첫 번째 페이지 사용
            
            # 필드명 매핑 (JSON 키 → 데이터 키)
            field_mapping = {
                # 상업송장
                "invoice_no_date": "Invoice No. and date",
                "lc_no_date": "L/C No. and date",
                "shipper_seller": "Shipper/Seller", 
                "buyer": "Buyer(if other than consignee)",
                "departure_date": "Departure date",
                "vessel_flight": "Vessel/flight",
                "from_location": "From",
                "to_location": "To",
                "terms_delivery_payment": "Terms of delivery and payment",
                "shipping_marks": "Shipping Marks",
                "package_count_type": "No.&kind of",
                "goods_description": "Goods",
                "quantity": "Quantity",
                "unit_price": "Unit price",
                "amount": "Amount",
                "signed_by": "Signed by"
            }
            
            # 각 필드에 대해 좌표를 사용해 데이터 삽입
            for coord_key, coord_info in coordinates.items():
                if coord_key in field_mapping:
                    data_key = field_mapping[coord_key]
                    if data_key in mapped_data and mapped_data[data_key]:
                        field_value = mapped_data[data_key]
                        
                        # 좌표 정보 추출
                        x = coord_info.get('x', 0)
                        y = coord_info.get('y', 0)
                        font_size = coord_info.get('font_size', 9)
                        
                        # PDF 좌표계는 하단 기준이므로 변환 필요
                        page_height = page.rect.height
                        pdf_y = page_height - y
                        
                        # 텍스트 삽입
                        page.insert_text(
                            point=(x, pdf_y),
                            text=str(field_value),
                            fontsize=font_size,
                            color=(0, 0, 0)  # 검은색
                        )
                        print(f"성공: {coord_key} ({x}, {y}) -> {field_value}")
                    else:
                        print(f"경고: 데이터 없음: {coord_key}")
                else:
                    print(f"경고: 매핑 없음: {coord_key}")
            
            # 결과 저장
            doc.save(output_path)
            doc.close()
            
            print(f"PDF 생성 완료: {output_path}")
            return True
            
        except Exception as e:
            print(f"PDF 생성 오류: {str(e)}")
            return False
    
    def generate_filled_pdf(self, doc_type: str, data: Dict[str, Any], output_path: str):
        """완성된 PDF 생성 - 좌표 기반"""
        try:
            # 템플릿 파일 경로 확인
            template_filename = self.template_files.get(doc_type)
            if not template_filename:
                print(f"템플릿 파일을 찾을 수 없음: {doc_type}")
                return False
            
            template_path = os.path.join(self.template_dir, template_filename)
            if not os.path.exists(template_path):
                print(f"템플릿 파일이 존재하지 않음: {template_path}")
                return False
            
            # 좌표 매핑 로드
            coordinates = self.load_coordinate_mapping(doc_type)
            if not coordinates:
                print(f"경고: 좌표 매핑이 없어 기존 방식으로 폴백")
                # 기존 방식으로 폴백
                mapped_data = self.map_data_to_new_templates(doc_type, data)
                success = self.fill_template_with_data(template_path, mapped_data, output_path)
            else:
                # 데이터 매핑
                mapped_data = self.map_data_to_new_templates(doc_type, data)
                print(f"매핑된 데이터: {mapped_data}")
                
                # 좌표 기반 PDF 생성
                success = self.fill_template_with_coordinates(template_path, mapped_data, coordinates, output_path)
            
            if success:
                print(f"{doc_type} PDF 생성 성공!")
                return True
            else:
                print(f"{doc_type} PDF 생성 실패!")
                return False
                
        except Exception as e:
            print(f"PDF 생성 중 오류: {str(e)}")
            return False
            
    def generate_commercial_invoice(self, data: Dict[str, Any], output_path: str):
        """상업송장 생성"""
        return self.generate_filled_pdf("상업송장", data, output_path)
        
    def generate_packing_list(self, data: Dict[str, Any], output_path: str):
        """포장명세서 생성"""
        return self.generate_filled_pdf("포장명세서", data, output_path)
        
    def generate_document(self, doc_type: str, data: Dict[str, Any], output_path: str):
        """범용 문서 생성"""
        return self.generate_filled_pdf(doc_type, data, output_path)

# 전역 인스턴스 생성
enhanced_template_pdf_generator = EnhancedTemplatePDFGenerator()

def generate_filled_pdf(doc_type: str, data: Dict[str, Any], output_path: str):
    """외부에서 호출할 함수"""
    return enhanced_template_pdf_generator.generate_filled_pdf(doc_type, data, output_path) 