"""엑셀 입출력. (2026-08-27 소실 → 재구성본)

master_companies.xlsx: master / run_log / daily_history 3시트.
Excel 열림(PermissionError) 대비 재시도 + _tmp 폴백.
"""
from __future__ import annotations

import logging
import shutil
import time
from pathlib import Path

import openpyxl

from app.config import settings
from app.models.schema import MASTER_COLUMNS, CompanyRecord

logger = logging.getLogger("pipeline.excel")

RUN_LOG_COLUMNS = ["run_id", "run_date", "run_started_at", "run_finished_at",
                   "inserted_count", "updated_count", "skipped_duplicate_count", "remarks"]


def _safe_write(wb, path: Path, retries: int = 6, wait: int = 10):
    for i in range(retries):
        try:
            wb.save(path)
            return path
        except PermissionError:
            logger.warning("파일 열림/권한 문제, %d초 후 재시도(%d/%d): %s", wait, i + 1, retries, path)
            time.sleep(wait)
    tmp = path.with_name(path.stem + "_tmp" + path.suffix)
    wb.save(tmp)
    logger.warning("원본 저장 실패 → 임시본 저장: %s", tmp)
    return tmp


def load_master() -> list[CompanyRecord]:
    path = settings.master_path
    if not path.exists():
        return []
    wb = openpyxl.load_workbook(path, read_only=True)
    if "master" not in wb.sheetnames:
        wb.close()
        return []
    ws = wb["master"]
    rows = ws.iter_rows(values_only=True)
    header = list(next(rows))
    idx = {h: i for i, h in enumerate(header)}
    out = []
    for r in rows:
        row = {c: (r[idx[c]] if c in idx and idx[c] < len(r) else "") for c in MASTER_COLUMNS}
        if not row.get("company_name"):
            continue
        out.append(CompanyRecord.from_row(row))
    wb.close()
    return out


def backup_master_if_exists():
    path = settings.master_path
    if path.exists():
        settings.backup_dir.mkdir(parents=True, exist_ok=True)
        from app.utils.date_utils import today_compact
        dst = settings.backup_dir / f"master_{today_compact()}.xlsx"
        try:
            shutil.copy2(path, dst)
        except Exception as e:
            logger.warning("백업 실패: %s", e)


def save_master(records: list[CompanyRecord], run_log_row: dict | None = None,
                daily_records: list[CompanyRecord] | None = None):
    path = settings.master_path
    # 기존 run_log/daily_history 보존
    prev_run_log, prev_daily = [], []
    if path.exists():
        try:
            wb0 = openpyxl.load_workbook(path, read_only=True)
            if "run_log" in wb0.sheetnames:
                it = wb0["run_log"].iter_rows(values_only=True)
                next(it, None)
                prev_run_log = [list(r) for r in it]
            if "daily_history" in wb0.sheetnames:
                it = wb0["daily_history"].iter_rows(values_only=True)
                next(it, None)
                prev_daily = [list(r) for r in it]
            wb0.close()
        except Exception:
            pass

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "master"
    ws.append(MASTER_COLUMNS)
    for rec in records:
        row = rec.to_row()
        ws.append([row.get(c, "") for c in MASTER_COLUMNS])

    ws_log = wb.create_sheet("run_log")
    ws_log.append(RUN_LOG_COLUMNS)
    for r in prev_run_log:
        ws_log.append(r)
    if run_log_row:
        ws_log.append([run_log_row.get(c, "") for c in RUN_LOG_COLUMNS])

    ws_hist = wb.create_sheet("daily_history")
    ws_hist.append(MASTER_COLUMNS)
    for r in prev_daily:
        ws_hist.append(r)
    for rec in (daily_records or []):
        row = rec.to_row()
        ws_hist.append([row.get(c, "") for c in MASTER_COLUMNS])

    saved = _safe_write(wb, path)
    logger.info("마스터 저장: %s (%d건)", saved.name, len(records))
    return saved


def write_daily_excel(daily_records: list[CompanyRecord], date_compact: str):
    path = settings.output_dir / f"daily_new_{date_compact}.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "daily"
    ws.append(MASTER_COLUMNS)
    for rec in daily_records:
        row = rec.to_row()
        ws.append([row.get(c, "") for c in MASTER_COLUMNS])
    saved = _safe_write(wb, path)
    logger.info("일일 파일 저장: %s (%d건)", saved.name, len(daily_records))
    return saved
