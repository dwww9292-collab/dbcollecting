"""CLI 진입점. (2026-08-27 소실 → 재구성본)

python -m app.main --run-once [--no-email]
"""
from __future__ import annotations

import argparse
import logging
import sys

from app.config import settings


def _setup_logging():
    settings.log_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(settings.log_dir / "pipeline.log", encoding="utf-8"),
        ],
    )


def main():
    parser = argparse.ArgumentParser(description="한국 기업 리드 자동수집 파이프라인")
    parser.add_argument("--run-once", action="store_true", help="파이프라인 1회 실행")
    parser.add_argument("--no-email", action="store_true", help="메일 발송 생략")
    parser.add_argument("--schedule", action="store_true", help="스케줄러 모드(미사용)")
    args = parser.parse_args()

    _setup_logging()
    log = logging.getLogger("pipeline")

    if args.run_once or not any([args.schedule]):
        from app.pipeline import run_daily_pipeline
        stats = run_daily_pipeline(send_email=not args.no_email)
        log.info("실행 통계: %s", stats)
        return 0
    log.info("옵션 없음: --run-once 를 사용하세요.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
