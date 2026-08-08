"""PGA trigger matching: structured lookup against the admin-maintained
PGATrigger table (app/api/admin.py), not free-text AI inference. Keyword
patterns are simple case-insensitive substrings/regex by design — this
table is meant to be editable by brokerage compliance staff without
touching code, so it stays intentionally simple rather than becoming its
own embedding-search system."""
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.rag.interfaces import PGATriggerDataSource, RetrievedPassage
from app.models.reference import PGATrigger


class PostgresPGATriggerDataSource(PGATriggerDataSource):
    def __init__(self, db: Session):
        self.db = db

    def match(self, description_text: str, hts_code: str | None) -> list[RetrievedPassage]:
        triggers = self.db.execute(select(PGATrigger).where(PGATrigger.is_active.is_(True))).scalars().all()
        hits = []
        text_lower = description_text.lower()
        for t in triggers:
            pattern_matches = re.search(t.keyword_pattern, text_lower, re.IGNORECASE) is not None
            hts_matches = (t.hts_prefix is None) or (hts_code is not None and hts_code.startswith(t.hts_prefix))
            if pattern_matches and hts_matches:
                hits.append(RetrievedPassage(
                    source_type="pga_trigger",
                    source_id=str(t.id),
                    identifier=f"{t.agency}: {t.requirement}",
                    text=f"[{t.agency}] {t.requirement} — {t.requirement_detail}",
                ))
        return hits
