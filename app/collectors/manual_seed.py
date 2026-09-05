"""수동 시드 수집기.

리서치(사람/에이전트)로 확보한 후보를 파이프라인에 주입하는 공식 통로.
`data/input/seed_candidates_YYYYMMDD.json` (또는 seed_candidates.json)
파일을 읽어 표준 레코드로 변환한다.
"""
from __future__ import annotations

import json
import logging

from app.collectors.base import BaseCollector
from app.config import settings
from app.models.schema import CompanyRecord
from app.utils.date_utils import today_compact
from app.utils.text_normalizer import normalize_company_name, clean_display_name
from app.utils.url_utils import normalize_url, extract_domain
from app.utils.validators import normalize_business_number, normalize_email, normalize_phone

logger = logging.getLogger("pipeline.collector.manual_seed")


class ManualSeedCollector(BaseCollector):
    """data/input 의 시드 JSON 파일을 읽는 수집기."""

    name = "수동시드"
    source_url = ""

    def collect(self) -> list[CompanyRecord]:
        candidates = []
        for fname in (f"seed_candidates_{today_compact()}.json", "seed_candidates.json"):
            path = settings.input_dir / fname
            if path.exists():
                candidates = json.loads(path.read_text(encoding="utf-8"))
                logger.info("[%s] 시드 파일 사용: %s (%d건)", self.name, fname, len(candidates))
                break
        records: list[CompanyRecord] = []
        for item in candidates:
            if not isinstance(item, dict):
                continue
            name = item.get("company_name", "")
            if not name:
                continue
            homepage = normalize_url(item.get("homepage_url", ""))
            rec = CompanyRecord(
                company_name=clean_display_name(name),
                company_name_normalized=normalize_company_name(name),
                company_name_en=item.get("company_name_en", ""),
                data_type=item.get("data_type", "기타"),
                investment_stage=item.get("investment_stage", ""),
                investment_amount_or_valuation=item.get("investment_amount", ""),
                industry_sector=item.get("industry", ""),
                business_registration_number=normalize_business_number(
                    item.get("business_registration_number", "")),
                representative_name=item.get("representative_name", ""),
                address=item.get("address", ""),
                official_email=normalize_email(item.get("official_email", "")),
                phone_primary=normalize_phone(item.get("phone_primary", "")),
                phone_secondary=normalize_phone(item.get("phone_secondary", "")),
                homepage_url=homepage,
                homepage_domain=extract_domain(homepage),
                source_site_name=item.get("source_site_name", self.name),
                source_url=item.get("source_url", ""),
                notes=item.get("note", ""),
            )
            records.append(rec)
        return records
