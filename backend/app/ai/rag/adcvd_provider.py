"""AD/CVD grounding source. Matches against actual scope text (per spec: not
a coarse country+commodity heuristic) via pgvector similarity, then filters
by country as a secondary, non-scoring constraint."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.rag.embeddings import embed_text
from app.ai.rag.interfaces import ADCVDDataSource, RetrievedPassage
from app.models.reference import ADCVDOrder


class PostgresADCVDDataSource(ADCVDDataSource):
    def __init__(self, db: Session):
        self.db = db

    def search(self, query_text: str, country: str | None, top_n: int = 5) -> list[RetrievedPassage]:
        query_vec = embed_text(query_text)
        stmt = select(ADCVDOrder)
        if country:
            stmt = stmt.where(ADCVDOrder.country == country)
        stmt = stmt.order_by(ADCVDOrder.embedding.cosine_distance(query_vec)).limit(top_n)
        rows = self.db.execute(stmt).scalars().all()
        return [
            RetrievedPassage(
                source_type="adcvd_order",
                source_id=str(r.id),
                identifier=r.case_number,
                text=f"{r.order_title} ({r.case_number}, {r.country}): {r.scope_text}"
                     + (f"\nExclusions: {r.exclusions_text}" if r.exclusions_text else ""),
                last_verified_at=r.last_verified_at.isoformat() if r.last_verified_at else None,
            )
            for r in rows
        ]
