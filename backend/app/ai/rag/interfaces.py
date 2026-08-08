"""Swappable-source design for grounding data. The classification pipeline
(app/ai/classification.py) only ever talks to these interfaces — never to a
specific data vendor or scraper directly — so the actual source (official
bulk download, licensed data vendor, or scraped/cached copy) can be swapped
without touching pipeline code.

See the top-level README "Data grounding: from sample to production" section
for exactly what's missing to go live with each of these.
"""
import abc
from dataclasses import dataclass


@dataclass
class RetrievedPassage:
    source_type: str      # "hts_reference" | "adcvd_order" | "cross_ruling" | "pga_trigger"
    source_id: str
    identifier: str        # hts_code / case_number / ruling_number / agency+requirement
    text: str               # the actual primary-source text Claude must cite from
    last_verified_at: str | None = None
    score: float = 0.0      # retrieval similarity score


class HTSDataSource(abc.ABC):
    @abc.abstractmethod
    def search(self, query_text: str, top_n: int = 5) -> list[RetrievedPassage]:
        ...


class ADCVDDataSource(abc.ABC):
    @abc.abstractmethod
    def search(self, query_text: str, country: str | None, top_n: int = 5) -> list[RetrievedPassage]:
        ...


class CROSSDataSource(abc.ABC):
    @abc.abstractmethod
    def search(self, query_text: str, top_n: int = 5) -> list[RetrievedPassage]:
        ...


class PGATriggerDataSource(abc.ABC):
    @abc.abstractmethod
    def match(self, description_text: str, hts_code: str | None) -> list[RetrievedPassage]:
        ...
