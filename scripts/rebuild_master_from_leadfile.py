#!/usr/bin/env python3
"""영업리드_정리본.xlsx(전체 시트) → master_companies.xlsx 복원 변환기.

2026-08-27 컨테이너 회수로 master 원본 소실. 채팅에 보존된 08-26 영업리드_정리본을
data/input/영업리드_정리본_recover.xlsx 로 올려두고 이 스크립트를 실행하면
master(3시트: master/run_log/daily_history)를 재구성한다.

사용: python3 scripts/rebuild_master_from_leadfile.py [입력_xlsx경로]
"""
from __future__ import annotations

import sys
from pathlib import Path

import openpyxl
from openpyxl.utils import get_column_letter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.utils.text_normalizer import normalize_company_name  # noqa: E402
from app.utils.url_utils import extract_domain  # type: ignore  # noqa: E402  (optional)

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_IN = ROOT / "data/input/영업리드_정리본_recover.xlsx"
OUT = ROOT / "data/output/master_companies.xlsx"

MASTER_COLUMNS = [
    "record_id", "company_name", "company_name_normalized", "company_name_en",
    "data_type", "investment_stage", "investment_amount_or_valuation", "industry_sector",
    "business_registration_number", "representative_name", "address",
    "official_email", "phone_primary", "phone_secondary",
    "homepage_url", "homepage_domain", "source_site_name", "source_url", "all_source_urls",
]

# 리드파일(전체 시트) 헤더 → master 컬럼
LEAD_TO_MASTER = {
    "회사명": "company_name",
    "데이터유형": "data_type",
    "투자단계": "investment_stage",
    "사업자번호": "business_registration_number",
    "대표자명": "representative_name",
    "대표전화": "phone_primary",
    "공식이메일": "official_email",
    "주소": "address",
    "업종": "industry_sector",
    "홈페이지": "homepage_url",
    "대표출처": "source_url",
}


def _domain(url: str) -> str:
    try:
        return extract_domain(url)
    except Exception:
        import re
        m = re.search(r"https?://([^/]+)", str(url or ""))
        return (m.group(1).lower().replace("www.", "") if m else "")


def main(inp: str | None = None):
    src = Path(inp) if inp else DEFAULT_IN
    if not src.exists():
        print(f"[대기] 입력 파일 없음: {src}")
        print("  → 채팅의 08-26 영업리드_정리본.xlsx 를 이 경로로 올린 뒤 다시 실행하세요.")
        return 1

    wb_in = openpyxl.load_workbook(src, read_only=True)
    ws = wb_in["전체"] if "전체" in wb_in.sheetnames else wb_in[wb_in.sheetnames[0]]
    rows = ws.iter_rows(values_only=True)
    header = list(next(rows))
    idx = {h: i for i, h in enumerate(header)}

    records = []
    for r in rows:
        def g(lead_col):
            i = idx.get(lead_col)
            return r[i] if i is not None and i < len(r) else ""
        name = g("회사명")
        if not name:
            continue
        rec = {c: "" for c in MASTER_COLUMNS}
        for lead_col, mcol in LEAD_TO_MASTER.items():
            rec[mcol] = g(lead_col) or ""
        rec["record_id"] = f"rec_{len(records)+1:04d}"
        rec["company_name_normalized"] = normalize_company_name(str(name))
        rec["homepage_domain"] = _domain(rec["homepage_url"])
        rec["source_site_name"] = "복원(영업리드정리본)"
        rec["all_source_urls"] = rec["source_url"]
        records.append(rec)
    wb_in.close()

    wb = openpyxl.Workbook()
    ws_m = wb.active
    ws_m.title = "master"
    ws_m.append(MASTER_COLUMNS)
    for rec in records:
        ws_m.append([rec[c] for c in MASTER_COLUMNS])
    for ci, c in enumerate(MASTER_COLUMNS, start=1):
        ws_m.column_dimensions[get_column_letter(ci)].width = 20
    wb.create_sheet("run_log").append(
        ["run_id", "run_date", "inserted_count", "updated_count", "remarks"])
    wb.create_sheet("daily_history").append(MASTER_COLUMNS)
    wb.save(OUT)
    print(f"복원 완료: {OUT} (master {len(records)}곳)")
    print("다음: python3 scripts/nsm_fill.py (nsm_uploaded.xlsx 있으면) → build_sales_leads.py")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else None))
