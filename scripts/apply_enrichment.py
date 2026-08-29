#!/usr/bin/env python3
"""검증된 보강 데이터를 master_companies.xlsx(master 시트)에 반영.

입력: JSON 배열 파일 (경로를 argv[1]로 전달)
  [{company_name, business_registration_number, phone_primary, official_email, brn_source_url}, ...]

규칙:
 - 기존 값이 비어있을 때만 채운다(덮어쓰지 않음).
 - 사업자번호는 체크섬 통과분만 반영.
 - 이메일/전화는 정규화 후 반영.
 - 사업자번호를 새로 채우면 all_source_urls 에 출처 추가.

주의: company_name 은 master 의 표기와 정규화 후 일치해야 매칭된다
(예: master가 '링크알파(LinqAlpha)'면 정규화 시 영문 포함되므로 주의).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import openpyxl
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.utils.validators import (  # noqa: E402
    is_valid_business_number, normalize_business_number,
    normalize_email, normalize_phone,
)
from app.utils.text_normalizer import normalize_company_name  # noqa: E402

MASTER = Path(__file__).resolve().parents[1] / "data/output/master_companies.xlsx"


def blank(v) -> bool:
    return v is None or (isinstance(v, float) and pd.isna(v)) or str(v).strip() in ("", "nan", "None")


def main(json_path: str):
    updates = json.loads(Path(json_path).read_text(encoding="utf-8"))
    by_norm = {}
    for u in updates:
        by_norm[normalize_company_name(u.get("company_name", ""))] = u

    wb = openpyxl.load_workbook(MASTER)
    ws = wb["master"]
    header = [c.value for c in ws[1]]
    col = {h: i + 1 for i, h in enumerate(header)}
    cn = col["company_name"]

    changed = []
    for r in range(2, ws.max_row + 1):
        name = ws.cell(row=r, column=cn).value
        if not name:
            continue
        u = by_norm.get(normalize_company_name(str(name)))
        if not u:
            continue
        row_changes = []

        brn = normalize_business_number(u.get("business_registration_number", ""))
        cur_brn = ws.cell(row=r, column=col["business_registration_number"]).value
        if brn and blank(cur_brn) and is_valid_business_number(brn):
            ws.cell(row=r, column=col["business_registration_number"]).value = brn
            row_changes.append(f"사업자번호={brn}")
            src = u.get("brn_source_url", "")
            if src and "all_source_urls" in col:
                cur = ws.cell(row=r, column=col["all_source_urls"]).value or ""
                if src not in str(cur):
                    ws.cell(row=r, column=col["all_source_urls"]).value = (
                        f"{cur} | {src}".strip(" |"))
        elif brn and blank(cur_brn) and not is_valid_business_number(brn):
            row_changes.append(f"사업자번호 체크섬실패-반려({brn})")

        ph = normalize_phone(u.get("phone_primary", ""))
        if ph and blank(ws.cell(row=r, column=col["phone_primary"]).value):
            ws.cell(row=r, column=col["phone_primary"]).value = ph
            row_changes.append(f"전화={ph}")

        em = normalize_email(u.get("official_email", ""))
        if em and blank(ws.cell(row=r, column=col["official_email"]).value):
            ws.cell(row=r, column=col["official_email"]).value = em
            row_changes.append(f"이메일={em}")

        if row_changes:
            changed.append((str(name), row_changes))

    wb.save(MASTER)
    print(f"반영 완료: {len(changed)}개 회사 갱신")
    for name, ch in changed:
        print(f"  {name}: {', '.join(ch)}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "enrichment.json")
