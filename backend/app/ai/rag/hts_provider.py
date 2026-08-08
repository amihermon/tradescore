"""Live-capable HTS grounding source: pgvector similarity search over
HTSReference rows ingested from USITC's official HTS data (see
scripts/ingest_hts.py, which ports the legacy prototype's USITC REST fetch
logic in legacy_risk_prototype/refdata_live.py into a full-schedule ingest)."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.rag.embeddings import embed_text
from app.ai.rag.interfaces import HTSDataSource, RetrievedPassage
from app.models.reference import HTSReference


class PostgresHTSDataSource(HTSDataSource):
    def __init__(self, db: Session):
        self.db = db

    def search(self, query_text: str, top_n: int = 5) -> list[RetrievedPassage]:
        query_vec = embed_text(query_text)
        stmt = (
            select(HTSReference)
            .order_by(HTSReference.embedding.cosine_distance(query_vec))
            .limit(top_n)
        )
        rows = self.db.execute(stmt).scalars().all()
        return [
            RetrievedPassage(
                source_type="hts_reference",
                source_id=str(r.id),
                identifier=r.hts_code,
                text=_format_hts_text(r),
                last_verified_at=r.last_verified_at.isoformat() if r.last_verified_at else None,
            )
            for r in rows
        ]


def _format_hts_text(r: HTSReference) -> str:
    parts = [f"HTS {r.hts_code}: {r.description}"]
    if r.general_rate:
        parts.append(f"General (MFN) rate: {r.general_rate}")
    if r.chapter_notes:
        parts.append(f"Chapter notes: {r.chapter_notes}")
    if r.gri_notes:
        parts.append(f"GRI notes: {r.gri_notes}")
    return "\n".join(parts)
