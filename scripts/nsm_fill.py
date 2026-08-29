#!/usr/bin/env python3
"""NSM 고객DB(nsm_uploaded.xlsx)에서 master의 빈 칸을 무료 보강.

master 각 레코드를 NSM과 (사업자번호10자리 → 회사명정규화) 순으로 매칭해,
비어있는 사업자번호(체크섬 통과분만)/대표전화/대표자명/주소를 채운다.
기존 값은 덮어쓰지 않는다. all_source_urls 에 'NSM고객DB' 태그를 남긴다.

주의: NSM 이름-매칭으로 채운 사업자번호는 반드시 별도로 대표자명을 대조해
동명이인 오매칭이 아닌지 검증할 것(build 후 수동 확인).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import openpyxl
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.utils.validators import is_valid_business_number, normalize_business_number, normalize_phone  # noqa: E402
from app.utils.text_normalizer import normalize_company_name  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MASTER = ROOT / "data/output/master_companies.xlsx"
NSM = ROOT / "data/input/nsm_uploaded.xlsx"


def blank(v) -> bool:
    return v is None or (isinstance(v, float) and pd.isna(v)) or str(v).strip() in ("", "nan", "None")


def norm_brn(v) -> str:
    return re.sub(r"\D", "", str(v or ""))


def strip_postal(addr: str) -> str:
    return re.sub(r"^\(?\d{5}\)?\s*", "", str(addr or "")).strip()


def is_dummy_phone(v: str) -> bool:
    """더미/플레이스홀더 전화(예: 051-000-0000, 02-0000-0000) 판별."""
    d = re.sub(r"\D", "", str(v or ""))
    if len(d) < 8:
        return True
    tail = d[2:]
    return "0000000" in d or tail == "0" * len(tail) or d.endswith("0000000")


def build_index():
    by_brn, by_name = {}, {}
    wb = openpyxl.load_workbook(NSM, read_only=True)
    for sh in wb.sheetnames:
        ws = wb[sh]
        rows = ws.iter_rows(values_only=True)
        header = list(next(rows))
        idx = {h: i for i, h in enumerate(header)}
        def gi(name): return idx.get(name)
        for r in rows:
            def val(name):
                i = gi(name)
                return r[i] if i is not None and i < len(r) else ""
            name = val("회사명")
            rec = {
                "brn": str(val("사업자번호") or ""),
                "phone": str(val("대표전화") or ""),
                "rep": str(val("대표자명") or ""),
                "addr": str(val("주소") or ""),
            }
            nb = norm_brn(rec["brn"])
            if len(nb) == 10 and nb not in by_brn:
                by_brn[nb] = rec
            nn = normalize_company_name(str(name or ""))
            if nn and nn not in by_name:
                by_name[nn] = rec
    wb.close()
    return by_brn, by_name


def main():
    by_brn, by_name = build_index()
    wb = openpyxl.load_workbook(MASTER)
    ws = wb["master"]
    header = [c.value for c in ws[1]]
    col = {h: i + 1 for i, h in enumerate(header)}

    changed = []
    for r in range(2, ws.max_row + 1):
        name = ws.cell(row=r, column=col["company_name"]).value
        if not name:
            continue
        cur_brn = ws.cell(row=r, column=col["business_registration_number"]).value
        nb = norm_brn(cur_brn)
        hit = by_brn.get(nb) if len(nb) == 10 else None
        if hit is None:
            hit = by_name.get(normalize_company_name(str(name)))
        if not hit:
            continue

        ch = []
        if blank(cur_brn):
            nbrn = normalize_business_number(hit["brn"])
            if nbrn and is_valid_business_number(nbrn):
                ws.cell(row=r, column=col["business_registration_number"]).value = nbrn
                ch.append(f"사업자번호={nbrn}")
        if blank(ws.cell(row=r, column=col["phone_primary"]).value):
            ph = normalize_phone(hit["phone"])
            if ph and not is_dummy_phone(ph):
                ws.cell(row=r, column=col["phone_primary"]).value = ph
                ch.append(f"전화={ph}")
        if "representative_name" in col and blank(ws.cell(row=r, column=col["representative_name"]).value):
            if hit["rep"].strip():
                ws.cell(row=r, column=col["representative_name"]).value = hit["rep"].strip()
                ch.append("대표자명")
        if "address" in col and blank(ws.cell(row=r, column=col["address"]).value):
            ad = strip_postal(hit["addr"])
            if ad:
                ws.cell(row=r, column=col["address"]).value = ad
                ch.append("주소")

        if ch:
            if "all_source_urls" in col:
                cur = ws.cell(row=r, column=col["all_source_urls"]).value or ""
                if "NSM고객DB" not in str(cur):
                    ws.cell(row=r, column=col["all_source_urls"]).value = f"{cur} | NSM고객DB".strip(" |")
            changed.append((str(name), ch))

    wb.save(MASTER)
    print(f"NSM 보강 완료: {len(changed)}개 회사")
    for name, ch in changed:
        print(f"  {name}: {', '.join(ch)}")


if __name__ == "__main__":
    main()
