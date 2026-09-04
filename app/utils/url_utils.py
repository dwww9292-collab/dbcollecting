"""URL 정규화·도메인 추출 유틸. (2026-08-27 소실 → 스펙 기반 재구성본)"""
from __future__ import annotations

import re


def normalize_url(v) -> str:
    s = str(v or "").strip()
    if not s:
        return ""
    if not re.match(r"^https?://", s, re.I):
        s = "https://" + s
    return s.rstrip("/")


def extract_domain(v) -> str:
    s = str(v or "").strip()
    m = re.search(r"https?://([^/]+)", s, re.I)
    host = m.group(1) if m else s
    host = host.split("/")[0].lower()
    return re.sub(r"^www\.", "", host)
