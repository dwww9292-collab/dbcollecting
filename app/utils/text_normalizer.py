"""회사명 정규화·표시명 정리 유틸.

주의: 2026-08-27 컨테이너 회수로 원본 소실 → 스펙 기반 재구성본.
normalize_company_name: 법인격 표기/특수문자/공백 제거 + 소문자화(중복판별용 키).
clean_display_name: 사람이 볼 표시명 정리(법인격만 정돈, 원형 유지).
"""
from __future__ import annotations

import re

_LEGAL_TOKENS = [
    "주식회사", "유한회사", "유한책임회사", "합자회사", "합명회사",
    "(주)", "（주）", "㈜", "(유)", "㈜", "주식회사)", "주)",
]


def normalize_company_name(v) -> str:
    """중복 판별용 정규화 키: 법인격/특수문자/공백 제거, 소문자."""
    s = str(v or "")
    s = s.replace("㈜", "").replace("（주）", "")
    s = re.sub(r"\(주\)|\(유\)|주식회사|유한회사|유한책임회사|합자회사|합명회사|주\)", "", s)
    s = re.sub(r"[^0-9A-Za-z가-힣]", "", s)
    return s.lower()


def clean_display_name(v) -> str:
    """표시용 이름: 앞뒤 법인격 표기 제거 후 공백 정리(원형 최대 보존)."""
    s = str(v or "").strip()
    s = re.sub(r"^\s*(주식회사|유한회사|\(주\)|㈜|\(유\))\s*", "", s)
    s = re.sub(r"\s*(주식회사|\(주\)|㈜|\(유\))\s*$", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s or str(v or "").strip()


def is_valid_value(v) -> bool:
    """의미있는 값인지(빈값/placeholder 아닌지)."""
    if v is None:
        return False
    s = str(v).strip()
    return s not in ("", "nan", "none", "None", "-", "N/A", "n/a", "null")


def more_specific(a, b) -> str:
    """두 값 중 더 구체적인(긴/비어있지 않은) 값 선택."""
    a_ok, b_ok = is_valid_value(a), is_valid_value(b)
    if a_ok and b_ok:
        return str(a) if len(str(a)) >= len(str(b)) else str(b)
    if a_ok:
        return str(a)
    if b_ok:
        return str(b)
    return ""
