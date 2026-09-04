"""검증·정규화 유틸.

주의: 2026-08-27 컨테이너 회수로 원본 소실 → 스펙 기반 재구성본.
사업자등록번호 체크섬(가중치 [1,3,7,1,3,7,1,3,5], 9번째 자리 ×5 후 십의자리, 검증) 준수.
"""
from __future__ import annotations

import re

_BRN_WEIGHTS = [1, 3, 7, 1, 3, 7, 1, 3, 5]


def normalize_business_number(v) -> str:
    """숫자만 남겨 10자리면 ###-##-##### 로, 아니면 원형 숫자열 반환."""
    d = re.sub(r"\D", "", str(v or ""))
    if len(d) == 10:
        return f"{d[:3]}-{d[3:5]}-{d[5:]}"
    return d


def is_valid_business_number(v) -> bool:
    """한국 사업자등록번호 체크섬 검증."""
    d = re.sub(r"\D", "", str(v or ""))
    if len(d) != 10:
        return False
    digits = [int(c) for c in d]
    s = sum(digits[i] * _BRN_WEIGHTS[i] for i in range(9))
    s += (digits[8] * 5) // 10
    check = (10 - (s % 10)) % 10
    return check == digits[9]


def normalize_phone(v) -> str:
    """전화번호 정규화: 숫자 추출 후 하이픈 포맷(대표적 패턴만)."""
    s = str(v or "").strip()
    if not s:
        return ""
    d = re.sub(r"[^\d]", "", s)
    if not d:
        return ""
    # 대표번호(1xxx-xxxx)
    if len(d) == 8 and d[0] == "1":
        return f"{d[:4]}-{d[4:]}"
    # 서울 02
    if d.startswith("02"):
        if len(d) == 9:
            return f"02-{d[2:5]}-{d[5:]}"
        if len(d) == 10:
            return f"02-{d[2:6]}-{d[6:]}"
    # 그 외 지역/휴대/070 등 3자리 국번
    if len(d) == 10:
        return f"{d[:3]}-{d[3:6]}-{d[6:]}"
    if len(d) == 11:
        return f"{d[:3]}-{d[3:7]}-{d[7:]}"
    return s


_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")


def normalize_email(v) -> str:
    s = str(v or "").strip().lower()
    m = _EMAIL_RE.search(s)
    return m.group(0) if m else ""


def find_business_number(text: str) -> str:
    for m in re.finditer(r"\d{3}-\d{2}-\d{5}", str(text or "")):
        if is_valid_business_number(m.group(0)):
            return normalize_business_number(m.group(0))
    return ""


def find_email(text: str) -> str:
    return normalize_email(text)


def find_phone(text: str) -> str:
    m = re.search(r"(0\d{1,2}|1\d{3})[-.\s]?\d{3,4}[-.\s]?\d{4}", str(text or ""))
    return normalize_phone(m.group(0)) if m else ""
