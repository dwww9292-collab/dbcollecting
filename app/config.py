"""설정. (2026-08-27 소실 → 재구성본)

민감정보(SMTP 계정/비밀번호)는 코드에 하드코딩하지 않고 .env/환경변수로만 읽는다.
예시 값은 넣지 않으며 변수명만 정의한다. 민감정보는 로그로 출력하지 않는다.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1]


@dataclass
class Settings:
    root: Path = ROOT
    input_dir: Path = ROOT / "data/input"
    output_dir: Path = ROOT / "data/output"
    backup_dir: Path = ROOT / "data/backup"
    log_dir: Path = ROOT / "data/logs"
    master_filename: str = "master_companies.xlsx"
    daily_top_n: int = 100

    # 메일 (환경변수에서만; 예시값 없음)
    smtp_host: str = field(default_factory=lambda: os.environ.get("SMTP_HOST", ""))
    smtp_port: int = field(default_factory=lambda: int(os.environ.get("SMTP_PORT", "0") or 0))
    smtp_user: str = field(default_factory=lambda: os.environ.get("SMTP_USER", ""))
    smtp_password: str = field(default_factory=lambda: os.environ.get("SMTP_PASSWORD", ""))
    mail_from: str = field(default_factory=lambda: os.environ.get("MAIL_FROM", ""))
    mail_to: str = field(default_factory=lambda: os.environ.get("MAIL_TO", ""))

    @property
    def master_path(self) -> Path:
        return self.output_dir / self.master_filename

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_host and self.smtp_user and self.smtp_password and self.mail_from and self.mail_to)

    def ensure_dirs(self):
        for d in (self.input_dir, self.output_dir, self.backup_dir, self.log_dir):
            d.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_dirs()
