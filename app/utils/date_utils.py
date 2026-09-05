"""날짜 유틸. (재구성본)"""
from __future__ import annotations
from datetime import datetime, timezone, timedelta

KST = timezone(timedelta(hours=9))


def now_kst() -> datetime:
    return datetime.now(KST)


def today_compact() -> str:
    return now_kst().strftime("%Y%m%d")


def today_iso() -> str:
    return now_kst().strftime("%Y-%m-%d")


def now_str() -> str:
    return now_kst().strftime("%Y-%m-%d %H:%M:%S")
