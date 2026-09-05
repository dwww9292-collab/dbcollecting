"""수집기 베이스. (재구성본)"""
from __future__ import annotations
import logging
from app.models.schema import CompanyRecord

logger = logging.getLogger("pipeline.collector")


class BaseCollector:
    name = "base"
    source_url = ""

    def collect(self) -> list[CompanyRecord]:
        raise NotImplementedError
