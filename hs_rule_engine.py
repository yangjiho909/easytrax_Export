#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
관세청 HS 부호 TSV 기반 규칙 엔진
- TSV(관세청_HS부호_20250101.xlsx - 2025.1.1..tsv)를 읽어 한글품목명에서 키워드를 추출
- 키워드→HS 코드 가중치를 생성하여 분류 스코어에 반영
"""

from __future__ import annotations

import os
import re
import pandas as pd
from typing import Dict, List, Tuple


def _tokenize_korean(text: str) -> List[str]:
    if not isinstance(text, str):
        return []
    # 한글/숫자/영문 유지 후 공백 분리
    cleaned = re.sub(r"[^0-9A-Za-z가-힣\s]", " ", text)
    parts = [p.strip() for p in cleaned.split() if p.strip()]
    # 1~2글자 토큰은 노이즈 가능성 높아 필터링
    return [p for p in parts if len(p) >= 2]


class KCSRuleEngine:
    def __init__(self, tsv_path: str):
        self.tsv_path = tsv_path
        self.keyword_to_hs_weights: Dict[str, Dict[str, float]] = {}
        self._loaded = False

    def load(self) -> None:
        if self._loaded:
            return
        if not self.tsv_path or not os.path.exists(self.tsv_path):
            return
        # 대용량 TSV 가정: 필요한 컬럼만 부분 로드
        usecols = [
            "HS부호", "한글품목명", "영문품목명", "HS부호내용", "한국표준무역분류명"
        ]
        try:
            df = pd.read_csv(self.tsv_path, sep="\t", dtype=str, usecols=usecols, low_memory=True)
        except Exception:
            # Excel에서 변환된 특수 파일명/인코딩 이슈 대비 재시도
            df = pd.read_csv(self.tsv_path, sep="\t", dtype=str, low_memory=True)

        df = df.fillna("")

        # 키워드 카운트 집계: 토큰 → {hs_code: count}
        temp: Dict[str, Dict[str, int]] = {}
        for _, row in df.iterrows():
            hs_code = str(row.get("HS부호", "")).strip()
            if not hs_code:
                continue
            fields = [
                str(row.get("한글품목명", "")),
                str(row.get("HS부호내용", "")),
                str(row.get("한국표준무역분류명", "")),
            ]
            tokens: List[str] = []
            for f in fields:
                tokens.extend(_tokenize_korean(f))
            # 중복 토큰 제거
            tokens = list(set(tokens))
            for tok in tokens:
                bucket = temp.setdefault(tok, {})
                bucket[hs_code] = bucket.get(hs_code, 0) + 1

        # 정규화: 각 토큰에 대해 최대치로 나눠 0~1 가중치로 변환
        for tok, hs_counts in temp.items():
            max_cnt = max(hs_counts.values()) if hs_counts else 1
            self.keyword_to_hs_weights[tok] = {
                hs: cnt / max_cnt for hs, cnt in hs_counts.items()
            }

        self._loaded = True

    def score(self, product_text: str, full_text: str) -> Dict[str, float]:
        """입력 텍스트의 토큰으로부터 HS 코드별 점수 집계 반환"""
        if not self._loaded:
            return {}
        text = f"{product_text or ''} {full_text or ''}".strip()
        tokens = list(set(_tokenize_korean(text)))
        hs_score: Dict[str, float] = {}
        for tok in tokens:
            weights = self.keyword_to_hs_weights.get(tok)
            if not weights:
                continue
            for hs, w in weights.items():
                hs_score[hs] = hs_score.get(hs, 0.0) + w
        return hs_score










