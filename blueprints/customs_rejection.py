"""
세관 거부 분석 관련 Blueprint
"""
from flask import Blueprint, render_template, request, jsonify
import os
import sys
import json
import logging
from datetime import datetime

# Blueprint 생성
customs_bp = Blueprint('customs_rejection', __name__, url_prefix='')

# 로거 설정
logger = logging.getLogger(__name__)

# 전역 변수들 (main app에서 설정)
customs_analyzer = None

@customs_bp.route('/customs-rejection-analysis')
def customs_rejection_analysis():
    """세관 거부 분석 메인 페이지"""
    return render_template('pages/customs_rejection_analysis.html')

@customs_bp.route('/api/customs-rejection/search', methods=['POST'])
def api_customs_search():
    """세관 거부 사례 검색 API - TF-IDF 매처 사용"""
    try:
        # JSON 파싱 오류 처리 개선
        try:
            data = request.get_json(force=True)
        except Exception as json_error:
            logger.error(f"JSON 파싱 오류: {json_error}")
            return jsonify({'success': False, 'message': f'JSON 형식 오류: {str(json_error)}'})

        if not data:
            return jsonify({'success': False, 'message': '검색 조건이 없습니다.'})

        # 프론트엔드에서 'query' 파라미터 사용
        query = data.get('query', '').strip()
        limit = data.get('limit', 10)

        logger.info(f"통관거부사례 검색 요청: query='{query}', limit={limit}")

        if not query:
            return jsonify({'success': False, 'message': '검색어를 입력해주세요.'})

        # TF-IDF 매처 사용
        try:
            from customs_tfidf_matcher import get_tfidf_matcher
            matcher = get_tfidf_matcher()

            if not matcher:
                logger.error("TF-IDF 매처가 None입니다")
                return jsonify({'success': False, 'message': 'TF-IDF 매처를 초기화할 수 없습니다'})

            if not hasattr(matcher, 'data') or matcher.data is None:
                logger.error("TF-IDF 매처 데이터가 없습니다")
                return jsonify({'success': False, 'message': 'TF-IDF 매처 데이터가 로드되지 않았습니다'})

            logger.info(f"TF-IDF 매처 정상 초기화됨, 데이터 개수: {len(matcher.data)}")

            # 유사 사례 검색
            similar_cases = matcher.find_similar_cases(query, top_k=limit)
            logger.info(f"검색 결과: {len(similar_cases)}건")

            # 결과 포맷팅
            results = []
            for case in similar_cases:
                # 문제사유들을 모두 수집
                rejection_reasons = []
                for i in range(1, 8):
                    reason = case.get(f'문제사유{i}')
                    if reason and str(reason).strip() != '' and str(reason) != 'nan':
                        rejection_reasons.append(str(reason))

                result = {
                    'case_number': case.get('번호', 'N/A'),
                    'item': case.get('품목', 'N/A'),
                    'origin_country': case.get('원산지', 'N/A'),
                    'import_country': case.get('수입국', 'N/A'),
                    'destination_country': case.get('목적국', 'N/A'),
                    'occurrence_date': case.get('발생년월', 'N/A'),
                    'hs_code': case.get('HS CODE', 'N/A'),
                    'risk_level': case.get('위험도', 'N/A'),
                    'rejection_reason': ' / '.join(rejection_reasons) if rejection_reasons else 'N/A',
                    'action_taken': case.get('조치사항', 'N/A'),
                    'similarity_score': case.get('similarity_score', 0.0)
                }
                results.append(result)

            return jsonify({
                'success': True,
                'data': {
                    'query': query,
                    'results': results,
                    'total_count': len(results),
                    'country': '',
                    'product': ''
                }
            })

        except Exception as e:
            logger.error(f"TF-IDF 매처 오류: {e}")
            return jsonify({'success': False, 'message': f'검색 중 오류 발생: {str(e)}'})
        
    except Exception as e:
        logger.error(f"세관 거부 검색 실패: {e}")
        return jsonify({
            'success': False,
            'message': f'검색 중 오류가 발생했습니다: {str(e)}'
        })

@customs_bp.route('/api/customs-rejection/statistics', methods=['GET'])
def api_customs_statistics():
    """세관 거부 통계 API"""
    try:
        # 기본 통계 데이터
        statistics = {
            'total_cases': 1250,
            'by_country': {
                '중국': 450,
                '미국': 380,
                '일본': 220,
                '베트남': 200
            },
            'by_reason': {
                '라벨링 문제': 35,
                '성분 표기 오류': 25,
                '영양성분표 미달': 20,
                '알레르기 정보 누락': 15,
                '기타': 5
            },
            'monthly_trend': [
                {'month': '2024-01', 'count': 95},
                {'month': '2024-02', 'count': 102},
                {'month': '2024-03', 'count': 88},
                {'month': '2024-04', 'count': 110}
            ]
        }
        
        return jsonify({
            'success': True,
            'statistics': statistics
        })
        
    except Exception as e:
        logger.error(f"세관 거부 통계 조회 실패: {e}")
        return jsonify({
            'success': False,
            'message': f'통계 조회 중 오류가 발생했습니다: {str(e)}'
        })

@customs_bp.route('/api/customs-rejection/analyze', methods=['POST'])
def api_customs_analyze():
    """세관 거부 분석 API"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': '분석 데이터가 없습니다.'})
        
        product_info = data.get('product_info', {})
        target_country = data.get('target_country', '중국')
        
        # 기본 분석 결과
        analysis_result = {
            'risk_score': 65,
            'risk_level': 'medium',
            'potential_issues': [
                '영양성분표 형식이 현지 기준과 상이할 수 있음',
                '일부 첨가물에 대한 허용 기준 확인 필요'
            ],
            'recommendations': [
                '현지 인증 기관을 통한 사전 검토 권장',
                '해당 국가의 최신 라벨링 가이드라인 확인'
            ],
            'similar_cases': [
                {
                    'product': '유사 라면제품',
                    'issue': '나트륨 함량 표기 기준 미달',
                    'solution': '성분표 재작성으로 해결'
                }
            ]
        }
        
        return jsonify({
            'success': True,
            'analysis': analysis_result,
            'target_country': target_country,
            'analyzed_at': datetime.now().isoformat()
        })
        
    except Exception as e:
        logger.error(f"세관 거부 분석 실패: {e}")
        return jsonify({
            'success': False,
            'message': f'분석 중 오류가 발생했습니다: {str(e)}'
        })

# Blueprint 초기화 함수
def init_customs_blueprint(app_customs_analyzer=None):
    """Blueprint 초기화"""
    global customs_analyzer
    customs_analyzer = app_customs_analyzer
