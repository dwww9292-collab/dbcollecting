"""마스터 스키마 & 레코드 모델. (2026-08-27 소실 → 재구성본)"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict

MASTER_COLUMNS = [
    "record_id", "company_name", "company_name_normalized", "company_name_en",
    "data_type", "investment_stage", "investment_amount_or_valuation", "industry_sector",
    "business_registration_number", "representative_name", "address",
    "official_email", "phone_primary", "phone_secondary",
    "homepage_url", "homepage_domain", "source_site_name", "source_url", "all_source_urls",
    "notes", "first_seen_date", "last_updated_date", "status",
]

# 우선순위 점수 (데이터유형 기반)
DATA_TYPE_ORDER = {
    "IPO임박": 100,
    "Pre-IPO": 80,
    "SeriesC+": 60,
    "유니콘/고성장": 40,
    "기타": 10,
}

STATUS_NEW = "신규"
STATUS_UPDATED = "업데이트"
STATUS_ACTIVE = "활성"


@dataclass
class CompanyRecord:
    company_name: str = ""
    company_name_normalized: str = ""
    company_name_en: str = ""
    data_type: str = "기타"
    investment_stage: str = ""
    investment_amount_or_valuation: str = ""
    industry_sector: str = ""
    business_registration_number: str = ""
    representative_name: str = ""
    address: str = ""
    official_email: str = ""
    phone_primary: str = ""
    phone_secondary: str = ""
    homepage_url: str = ""
    homepage_domain: str = ""
    source_site_name: str = ""
    source_url: str = ""
    all_source_urls: str = ""
    notes: str = ""
    first_seen_date: str = ""
    last_updated_date: str = ""
    status: str = STATUS_ACTIVE
    record_id: str = ""

    def priority(self) -> int:
        return DATA_TYPE_ORDER.get(self.data_type, 10)

    def to_row(self) -> dict:
        return {c: getattr(self, c, "") for c in MASTER_COLUMNS}

    @classmethod
    def from_row(cls, row: dict) -> "CompanyRecord":
        rec = cls()
        for c in MASTER_COLUMNS:
            if c in row and row[c] is not None:
                setattr(rec, c, row[c])
        return rec
