#!/usr/bin/env python3
"""영업리드_정리본.xlsx 재생성기.

master_companies.xlsx(master 시트)를 읽어 NSM 고객DB(nsm_uploaded.xlsx)와
매칭한 뒤, 등급/영업세그먼트/NSM구매제품군을 붙여 영업리드_정리본.xlsx를 만든다.

세그먼트 분류(구매제품군 토큰 기준 워터폴):
  ICUBE/ICUBE G20/ERP-iU/OmniEsol  → X. 대상아님
  Amaranth 10 / Amaranth 10 클라우드 → C. A10 보유
  WEHAGO                            → B. WEHAGO 보유
  그 외(제품 없음/신규)              → A. 신규

등급:
  완성   = 사업자번호 有 AND (대표전화 OR 공식이메일)
  부분   = 사업자번호 · 연락처 중 하나만
  미보강 = 둘 다 없음
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
MASTER = ROOT / "data/output/master_companies.xlsx"
NSM = ROOT / "data/input/nsm_uploaded.xlsx"
OUT = ROOT / "data/output/영업리드_정리본.xlsx"

HEADERS = [
    "순번", "등급", "영업세그먼트", "회사명", "NSM구매제품군", "NSM고객여부",
    "데이터유형", "투자단계", "사업자번호", "대표자명", "대표전화", "공식이메일",
    "주소", "업종", "홈페이지", "대표출처",
]

SEG_A = "A. 신규 (WEHAGO·A10 잠재)"
SEG_B = "B. WEHAGO 보유 (A10 잠재)"
SEG_C = "C. A10 보유 (SI·PMS 잠재)"
SEG_X = "X. 대상아님 (ICUBE·iU·OmniEsol)"

SEG_TABS = [
    ("A.신규", SEG_A, "2E7D32"),
    ("B.WEHAGO보유", SEG_B, "1565C0"),
    ("C.A10보유", SEG_C, "6A1B9A"),
    ("X.대상아님", SEG_X, "757575"),
]

GRADE_FILL = {
    "완성": PatternFill("solid", fgColor="C6EFCE"),
    "부분": PatternFill("solid", fgColor="FFEB9C"),
    "미보강": PatternFill("solid", fgColor="FFC7CE"),
}
NSM_COL_FILL = PatternFill("solid", fgColor="FCE4D6")
NSM_HDR_FILL = PatternFill("solid", fgColor="C55A11")
WHITE_BOLD = Font(color="FFFFFF", bold=True)


def norm_name(v) -> str:
    s = str(v or "")
    s = re.sub(r"주식회사|\(주\)|㈜|\(유\)|유한회사|주\)", "", s)
    s = re.sub(r"[^0-9A-Za-z가-힣]", "", s)
    return s.lower()


def norm_brn(v) -> str:
    return re.sub(r"\D", "", str(v or ""))


def toks(v) -> set[str]:
    return set(p.strip() for p in str(v or "").strip().strip("[]").split(",") if p.strip())


def segment_of(products: str) -> str:
    s = toks(products)
    if s & {"ICUBE", "ICUBE G20", "ERP-iU", "OmniEsol"}:
        return SEG_X
    if s & {"Amaranth 10", "Amaranth 10 클라우드"}:
        return SEG_C
    if "WEHAGO" in s:
        return SEG_B
    return SEG_A


def strip_postal(addr: str) -> str:
    return re.sub(r"^\(?\d{5}\)?\s*", "", str(addr or "")).strip()


def build_nsm_index():
    by_brn, by_name = {}, {}
    if not NSM.exists():
        return by_brn, by_name
    wb = openpyxl.load_workbook(NSM, read_only=True)
    for sh in wb.sheetnames:
        ws = wb[sh]
        rows = ws.iter_rows(values_only=True)
        header = list(next(rows))
        idx = {h: i for i, h in enumerate(header)}
        ci, bi, pi = idx.get("회사명"), idx.get("사업자번호"), idx.get("구매제품군")
        for r in rows:
            if ci is None:
                continue
            name = r[ci] if ci < len(r) else ""
            prod = r[pi] if pi is not None and pi < len(r) else ""
            brn = r[bi] if bi is not None and bi < len(r) else ""
            rec = {"products": str(prod or ""), "name": str(name or "")}
            nb = norm_brn(brn)
            if len(nb) == 10 and nb not in by_brn:
                by_brn[nb] = rec
            nn = norm_name(name)
            if nn and nn not in by_name:
                by_name[nn] = rec
    wb.close()
    return by_brn, by_name


def load_master():
    wb = openpyxl.load_workbook(MASTER, read_only=True)
    ws = wb["master"]
    rows = ws.iter_rows(values_only=True)
    header = list(next(rows))
    idx = {h: i for i, h in enumerate(header)}
    out = []
    for r in rows:
        def g(col):
            i = idx.get(col)
            return r[i] if i is not None and i < len(r) else ""
        if not g("company_name"):
            continue
        out.append({
            "company_name": str(g("company_name") or ""),
            "brn": str(g("business_registration_number") or ""),
            "rep": str(g("representative_name") or ""),
            "phone": str(g("phone_primary") or ""),
            "email": str(g("official_email") or ""),
            "address": str(g("address") or ""),
            "industry": str(g("industry_sector") or ""),
            "homepage": str(g("homepage_url") or ""),
            "data_type": str(g("data_type") or ""),
            "stage": str(g("investment_stage") or ""),
            "source": str(g("source_url") or ""),
        })
    wb.close()
    return out


def grade_of(rec) -> str:
    has_brn = bool(str(rec["brn"]).strip())
    has_contact = bool(str(rec["phone"]).strip() or str(rec["email"]).strip())
    if has_brn and has_contact:
        return "완성"
    if has_brn or has_contact:
        return "부분"
    return "미보강"


def build_rows():
    by_brn, by_name = build_nsm_index()
    master = load_master()
    rows = []
    for rec in master:
        nb = norm_brn(rec["brn"])
        nn = norm_name(rec["company_name"])
        hit = None
        if len(nb) == 10:
            hit = by_brn.get(nb)
        if hit is None:
            hit = by_name.get(nn)
        products = hit["products"] if hit else ""
        nsm_flag = "기존고객" if hit else "신규"
        seg = segment_of(products) if hit else SEG_A
        rows.append({
            "등급": grade_of(rec),
            "영업세그먼트": seg,
            "회사명": rec["company_name"],
            "NSM구매제품군": products,
            "NSM고객여부": nsm_flag,
            "데이터유형": rec["data_type"],
            "투자단계": rec["stage"],
            "사업자번호": rec["brn"],
            "대표자명": rec["rep"],
            "대표전화": rec["phone"],
            "공식이메일": rec["email"],
            "주소": strip_postal(rec["address"]),
            "업종": rec["industry"],
            "홈페이지": rec["homepage"],
            "대표출처": rec["source"],
        })
    seg_order = {SEG_A: 0, SEG_B: 1, SEG_C: 2, SEG_X: 3}
    grade_order = {"완성": 0, "부분": 1, "미보강": 2}
    rows.sort(key=lambda x: (seg_order.get(x["영업세그먼트"], 9),
                             grade_order.get(x["등급"], 9), x["회사명"]))
    return rows


NSM_COLS = {"NSM구매제품군", "NSM고객여부"}
COL_WIDTHS = {
    "순번": 6, "등급": 7, "영업세그먼트": 24, "회사명": 20, "NSM구매제품군": 30,
    "NSM고객여부": 11, "데이터유형": 11, "투자단계": 26, "사업자번호": 14,
    "대표자명": 10, "대표전화": 15, "공식이메일": 24, "주소": 46, "업종": 26,
    "홈페이지": 30, "대표출처": 30,
}


def write_sheet(ws, data, seq_header, hdr_color):
    ws.append([seq_header] + HEADERS[1:])
    for ci, h in enumerate(HEADERS, start=1):
        c = ws.cell(row=1, column=ci)
        c.font = WHITE_BOLD
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.fill = NSM_HDR_FILL if h in NSM_COLS else PatternFill("solid", fgColor=hdr_color)
    for i, row in enumerate(data, start=1):
        vals = [i] + [row[h] for h in HEADERS[1:]]
        ws.append(vals)
        r = i + 1
        ws.cell(row=r, column=2).fill = GRADE_FILL.get(row["등급"], PatternFill())
        for h in NSM_COLS:
            ws.cell(row=r, column=HEADERS.index(h) + 1).fill = NSM_COL_FILL
    ws.freeze_panes = "A2"
    for ci, h in enumerate(HEADERS, start=1):
        ws.column_dimensions[get_column_letter(ci)].width = COL_WIDTHS.get(h, 14)


def main():
    rows = build_rows()
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "요약"
    total = len(rows)
    by_grade = {g: sum(1 for r in rows if r["등급"] == g) for g in ("완성", "부분", "미보강")}
    nsm_cust = sum(1 for r in rows if r["NSM고객여부"] == "기존고객")
    ws.append(["영업리드 정리본 요약"])
    ws["A1"].font = Font(bold=True, size=14)
    ws.append([])
    ws.append(["총 리드 수", total])
    ws.append(["NSM 기존고객", nsm_cust])
    ws.append(["신규(비고객)", total - nsm_cust])
    ws.append([])
    ws.append(["■ 등급별"])
    for g in ("완성", "부분", "미보강"):
        ws.append([g, by_grade[g]])
    ws.append([])
    ws.append(["■ 영업세그먼트별"])
    for name, seg in [("A. 신규", SEG_A), ("B. WEHAGO 보유", SEG_B),
                      ("C. A10 보유", SEG_C), ("X. 대상아님", SEG_X)]:
        ws.append([name, sum(1 for r in rows if r["영업세그먼트"] == seg)])
    ws.column_dimensions["A"].width = 20
    ws.column_dimensions["B"].width = 10

    write_sheet(wb.create_sheet("전체"), rows, "순번", "37474F")
    for tab, seg, color in SEG_TABS:
        sub = [r for r in rows if r["영업세그먼트"] == seg]
        write_sheet(wb.create_sheet(tab), sub, "세그순번", color)

    wb.save(OUT)
    print(f"저장 완료: {OUT}")
    print(f"총 {total}곳 | 완성 {by_grade['완성']} · 부분 {by_grade['부분']} · 미보강 {by_grade['미보강']}")
    print(f"NSM 기존고객 {nsm_cust} · 신규 {total - nsm_cust}")


if __name__ == "__main__":
    sys.exit(main())
