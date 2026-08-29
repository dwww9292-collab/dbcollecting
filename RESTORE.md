# 한국 기업 리드 파이프라인 — 복구 가이드 (RESTORE)

> 2026-08-27 클라우드 컨테이너 회수로 작업 트리가 초기화됨. 원격 저장소가 비어 있고
> 그동안 GitHub 푸시가 403으로 막혀 있어(Claude GitHub 앱 미설치) 로컬 커밋이 모두 소실.
> 이 문서는 세션 기록에서 되살린 **재사용 스크립트 + 복구 절차**입니다.

## 0. 가장 먼저 (영구 저장 열기)
1. **Claude GitHub 앱 설치**: https://github.com/apps/claude/installations/select_target
   - 이게 되어야 앞으로의 커밋이 원격(`dwww9292-collab/dbcollecting`)에 실제 저장됨.
   - 안 되면 컨테이너가 회수될 때마다 또 사라짐(이번 사고의 근본 원인).
2. **nsm_uploaded.xlsx 재업로드**: 사내 NSM 도구로 다시 내보내 `data/input/nsm_uploaded.xlsx` 로.
   - NSM 구매제품군·영업세그먼트·무료 사업자번호/전화 보강의 원천. 사용자만 재생성 가능.

## 1. 최종 산출물 위치 (데이터는 안전)
- **`영업리드_정리본.xlsx` (246곳 / 완성 237, 2026-08-26 오후 기준)** 은 매 실행마다
  채팅 첨부로 전달됨. 이 대화의 08-26 첨부가 가장 완전한 사본 = 마스터 데이터 전체.
- 이 파일에서 `master_companies.xlsx`(master 시트)를 역으로 재구성 가능(아래 3-B).

## 2. 프로젝트 구조
```
app/                      # 파이프라인 코어 (원 코드베이스; 세션 기록에서 별도 복원 필요)
  main.py                 #   CLI: --run-once --no-email --rebuild-daily --date ...
  pipeline.py             #   collect→dedup→enrich→upsert→daily→email 오케스트레이션
  config.py               #   settings(input_dir/output_dir, SMTP 등 .env 기반)
  models/schema.py        #   MASTER_COLUMNS, CompanyRecord, 상태상수
  services/excel_service.py  # load_master/save_master (master/run_log/daily_history 3시트)
  collectors/manual_seed.py  # data/input/seed_candidates_YYYYMMDD.json 를 표준레코드로
  collectors/*.py         #   웹수집기(에그리스 프록시로 대부분 차단 → 시드 JSON이 주경로)
  utils/validators.py     #   사업자번호 체크섬, 전화/이메일 정규화
  utils/text_normalizer.py#   normalize_company_name (주식회사/(주)/㈜/공백 제거, 소문자)
scripts/
  build_sales_leads.py    # ★ master → 영업리드_정리본.xlsx 재생성 (A/B/C/X 세그먼트 탭)
  nsm_fill.py             # ★ nsm_uploaded.xlsx 로 master 빈칸 무료보강(더미전화 반려)
  apply_enrichment.py     # ★ 검증된 보강 JSON 을 master 에 반영(체크섬 게이트)
  nsm_sync.py             # 사용자 PC용 NSM 수집기(사내망 전용, 세션 기록에서 복원)
data/input/  seed_candidates_YYYYMMDD.json, nsm_uploaded.xlsx
data/output/ master_companies.xlsx, 영업리드_정리본.xlsx, daily_new_YYYYMMDD.xlsx
```
★ = 이 복구 킷에 포함(scripts/). app/* 는 세션 기록(transcript)에서 복원해야 함.

## 3. master_companies.xlsx 스키마 (master 시트 주요 컬럼)
`record_id, company_name, company_name_normalized, company_name_en, data_type,
investment_stage, investment_amount_or_valuation, industry_sector,
business_registration_number, representative_name, address, official_email,
phone_primary, phone_secondary, homepage_url, homepage_domain,
source_site_name, source_url, all_source_urls, ...`

- 3-A. app/ 이 복원되면: `python -m app.main --run-once --no-email` 로 시드 JSON 수집·업서트.
- 3-B. app/ 없이 급하면: 08-26 `영업리드_정리본.xlsx`(전체 시트)에서 회사명/사업자번호/
  대표자명/대표전화/공식이메일/주소/업종/홈페이지/데이터유형/투자단계/대표출처 를 읽어
  위 컬럼명으로 매핑해 `master`(+빈 `run_log`,`daily_history`) 3시트 xlsx 저장.

## 4. 등급·세그먼트 규칙 (build_sales_leads.py 에 구현)
- 등급: 완성=사업자번호 AND (전화 OR 이메일) / 부분=하나만 / 미보강=둘다없음
- 세그먼트(NSM 구매제품군 토큰 워터폴):
  - ICUBE/ICUBE G20/ERP-iU/OmniEsol → **X.대상아님**(이미 더존 ERP 사용)
  - Amaranth 10/클라우드 → **C.A10보유** / WEHAGO → **B.WEHAGO보유** / 그외·비고객 → **A.신규**

## 5. 일일 워크플로 (검증된 리듬)
- **오전(발굴)**: 리서치 에이전트로 국내 IPO/상장/투자유치 신규기업 발굴(기존 마스터 제외)
  → 시드 JSON 작성 → `--run-once --no-email` → 오염(해외/헤드라인조각) 레코드 제거
  → `nsm_fill.py` 무료보강 → 이름매칭 사업자번호는 **대표자명 대조로 동명이인 검증**
  → `build_sales_leads.py` → 커밋/푸시 → 채팅 첨부.
- **오후(보강)**: 미보강/부분 리드에 리서치 에이전트로 사업자번호/연락처 보강
  → `apply_enrichment.py`(체크섬 게이트) → 재생성 → 커밋/푸시 → 첨부.

## 6. 데이터 품질 규칙 (반드시 유지)
- 사업자번호는 **체크섬 통과분만** 반영. 확신 없으면 공란(추정 금지).
- 이름매칭으로 얻은 사업자번호는 **대표자명/주소 대조 필수**(동명이인 오매칭 방지).
- **알려진 오염 사업자번호(절대 사용 금지)**:
  `469-87-00966`(WOW파트너스/wowtale 푸터), `206-87-09615`(더블에이스),
  `139-87-00196`(nextunicorn 푸터), `772-88-01489`(innoforest 푸터),
  rocketpunch 등 각 플랫폼 푸터 번호. 스크래핑 시 회사에 잘못 붙는 상습 오염.
- 해외/미국법인 및 해외본사 한국지사 제외. 헤드라인 조각·제품명·인물명은 회사명 아님.
- 민감정보(메일 계정/비번/SMTP, NSM 쿠키·토큰)는 코드/로그/저장소에 하드코딩 금지(.env).

## 7. 알려진 제약
- 이 클라우드 환경은 외부 WebFetch가 에그리스 정책으로 차단 → 웹수집기·홈페이지 크롤 불가.
  발굴/보강은 리서치 에이전트(WebSearch) + 시드 JSON 이 주경로.
- SMTP 미설정 → ipjw@duzon119.co.kr 자동발송 미작동(.env 설정 필요).
