"""파이프라인 오케스트레이션. (2026-08-27 소실 → 재구성본)

수집(수동시드) → 마스터 대비 중복제거/병합(업서트) → 일일 신규 선정 → 저장.
웹수집기는 에그리스 프록시로 차단되므로 수동시드(리서치→시드JSON)가 주경로.
"""
from __future__ import annotations

import logging
import re
import uuid

from app.collectors.manual_seed import ManualSeedCollector
from app.config import settings
from app.models.schema import CompanyRecord, STATUS_NEW, STATUS_UPDATED
from app.services import excel_service
from app.utils.date_utils import today_compact, today_iso, now_str
from app.utils.text_normalizer import normalize_company_name, is_valid_value, more_specific

logger = logging.getLogger("pipeline")

COLLECTOR_CLASSES = [ManualSeedCollector]

MERGE_FIELDS = [
    "company_name_en", "investment_stage", "investment_amount_or_valuation",
    "industry_sector", "business_registration_number", "representative_name",
    "address", "official_email", "phone_primary", "phone_secondary",
    "homepage_url", "homepage_domain", "source_url", "notes",
]


def _brn_digits(v) -> str:
    return re.sub(r"\D", "", str(v or ""))


def _key_indexes(master: list[CompanyRecord]):
    by_brn, by_name = {}, {}
    for rec in master:
        nb = _brn_digits(rec.business_registration_number)
        if len(nb) == 10:
            by_brn.setdefault(nb, rec)
        nn = rec.company_name_normalized or normalize_company_name(rec.company_name)
        if nn:
            by_name.setdefault(nn, rec)
    return by_brn, by_name


def _find_match(cand: CompanyRecord, by_brn, by_name):
    nb = _brn_digits(cand.business_registration_number)
    if len(nb) == 10 and nb in by_brn:
        return by_brn[nb]
    nn = cand.company_name_normalized or normalize_company_name(cand.company_name)
    if nn and nn in by_name:
        return by_name[nn]
    return None


def _merge(existing: CompanyRecord, cand: CompanyRecord) -> bool:
    changed = False
    for f in MERGE_FIELDS:
        cur = getattr(existing, f, "")
        new = getattr(cand, f, "")
        if not is_valid_value(cur) and is_valid_value(new):
            setattr(existing, f, new)
            changed = True
        elif f in ("investment_stage", "industry_sector", "address") and is_valid_value(new):
            best = more_specific(cur, new)
            if best != str(cur):
                setattr(existing, f, best)
                changed = True
    # 데이터유형은 더 높은 우선순위로 승격
    if cand.priority() > existing.priority():
        existing.data_type = cand.data_type
        changed = True
    # 출처 누적
    if is_valid_value(cand.source_url) and cand.source_url not in str(existing.all_source_urls):
        existing.all_source_urls = f"{existing.all_source_urls} | {cand.source_url}".strip(" |")
        changed = True
    if changed:
        existing.last_updated_date = today_iso()
        existing.status = STATUS_UPDATED
    return changed


def collect_candidates() -> list[CompanyRecord]:
    cands = []
    for cls in COLLECTOR_CLASSES:
        try:
            cands.extend(cls().collect())
        except Exception as e:
            logger.warning("수집기 %s 실패: %s", cls.__name__, e)
    return cands


def run_daily_pipeline(send_email: bool = True) -> dict:
    run_id = f"run_{today_compact()}_{uuid.uuid4().hex[:6]}"
    started = now_str()
    logger.info("==== 파이프라인 시작: %s ====", run_id)

    master = excel_service.load_master()
    by_brn, by_name = _key_indexes(master)

    candidates = collect_candidates()
    # 일일 내부 중복 제거(정규화명 기준)
    seen, deduped = set(), []
    for c in candidates:
        nn = c.company_name_normalized or normalize_company_name(c.company_name)
        if nn in seen:
            continue
        seen.add(nn)
        deduped.append(c)
    logger.info("일일 내부 중복 제거: %d -> %d", len(candidates), len(deduped))

    inserted, updated, skipped = 0, 0, 0
    daily_new = []
    for c in deduped:
        match = _find_match(c, by_brn, by_name)
        if match is None:
            c.record_id = f"rec_{uuid.uuid4().hex[:10]}"
            c.first_seen_date = today_iso()
            c.last_updated_date = today_iso()
            c.status = STATUS_NEW
            if not c.all_source_urls:
                c.all_source_urls = c.source_url
            master.append(c)
            nb = _brn_digits(c.business_registration_number)
            if len(nb) == 10:
                by_brn[nb] = c
            nn = c.company_name_normalized or normalize_company_name(c.company_name)
            if nn:
                by_name[nn] = c
            inserted += 1
            daily_new.append(c)
        else:
            if _merge(match, c):
                updated += 1
            else:
                skipped += 1

    date_compact = today_compact()
    if daily_new:
        excel_service.write_daily_excel(daily_new, date_compact)

    run_log_row = {
        "run_id": run_id, "run_date": today_iso(),
        "run_started_at": started, "run_finished_at": now_str(),
        "inserted_count": inserted, "updated_count": updated,
        "skipped_duplicate_count": skipped, "remarks": "" if send_email else "no-email",
    }
    excel_service.backup_master_if_exists()
    excel_service.save_master(master, run_log_row, daily_new)

    logger.info("==== 종료: 신규 %d / 업데이트 %d / 스킵 %d / 일일선정 %d ====",
                inserted, updated, skipped, len(daily_new))

    if send_email and settings.smtp_configured:
        try:
            from app.services.email_service import send_daily_email
            send_daily_email(daily_new, master)
        except Exception as e:
            logger.warning("메일 발송 실패: %s", e)
    elif send_email:
        logger.warning("SMTP 미설정 → 메일 생략(.env 필요)")

    return {"run_id": run_id, "inserted": inserted, "updated": updated,
            "skipped": skipped, "daily_new": len(daily_new), "master_total": len(master)}
