#!/usr/bin/env python3
"""복구 부트스트랩: 세션기록에서 되살린 시드(0821~0826)로 master를 재구성.

컨테이너 회수로 소실된 master를 복원하기 위해, 복구된 시드 JSON들을
순서대로 파이프라인 업서트에 통과시켜 master_companies.xlsx 를 새로 만든다.
(초기 162곳은 이 기록 이전이라 미포함 — 08-26 영업리드정리본 재업로드 시 병합)
"""
from __future__ import annotations

import glob
import json
import uuid
from pathlib import Path

import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.models.schema import CompanyRecord, STATUS_NEW  # noqa: E402
from app.services import excel_service  # noqa: E402
from app.pipeline import _find_match, _key_indexes, _merge, _brn_digits  # noqa: E402
from app.utils.text_normalizer import normalize_company_name, clean_display_name  # noqa: E402
from app.utils.url_utils import normalize_url, extract_domain  # noqa: E402
from app.utils.validators import normalize_business_number, normalize_email, normalize_phone  # noqa: E402
from app.utils.date_utils import today_iso  # noqa: E402


def rec_from_item(item: dict) -> CompanyRecord:
    name = item.get("company_name", "")
    homepage = normalize_url(item.get("homepage_url", ""))
    return CompanyRecord(
        company_name=clean_display_name(name),
        company_name_normalized=normalize_company_name(name),
        company_name_en=item.get("company_name_en", ""),
        data_type=item.get("data_type", "기타"),
        investment_stage=item.get("investment_stage", ""),
        investment_amount_or_valuation=item.get("investment_amount", ""),
        industry_sector=item.get("industry", ""),
        business_registration_number=normalize_business_number(item.get("business_registration_number", "")),
        representative_name=item.get("representative_name", ""),
        address=item.get("address", ""),
        official_email=normalize_email(item.get("official_email", "")),
        phone_primary=normalize_phone(item.get("phone_primary", "")),
        homepage_url=homepage,
        homepage_domain=extract_domain(homepage),
        source_site_name=item.get("source_site_name", "IPO/투자리서치"),
        source_url=item.get("source_url", ""),
        all_source_urls=item.get("source_url", ""),
        notes=item.get("note", ""),
    )


def main():
    master: list[CompanyRecord] = excel_service.load_master()
    by_brn, by_name = _key_indexes(master)
    inserted = updated = 0
    for path in sorted(glob.glob(str(ROOT / "data/input/seed_candidates_2026*.json"))):
        items = json.loads(Path(path).read_text(encoding="utf-8"))
        for item in items:
            if not isinstance(item, dict) or not item.get("company_name"):
                continue
            cand = rec_from_item(item)
            match = _find_match(cand, by_brn, by_name)
            if match is None:
                cand.record_id = f"rec_{uuid.uuid4().hex[:10]}"
                cand.first_seen_date = today_iso()
                cand.last_updated_date = today_iso()
                cand.status = STATUS_NEW
                master.append(cand)
                nb = _brn_digits(cand.business_registration_number)
                if len(nb) == 10:
                    by_brn[nb] = cand
                nn = cand.company_name_normalized
                if nn:
                    by_name[nn] = cand
                inserted += 1
            else:
                if _merge(match, cand):
                    updated += 1
    excel_service.save_master(master)
    print(f"부트스트랩 완료: master {len(master)}곳 (신규 {inserted} / 병합 {updated})")


if __name__ == "__main__":
    main()
