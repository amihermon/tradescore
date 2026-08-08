"""CBP CROSS binding-ruling grounding source: prior classification decisions
on similar products, retrieved by similarity over ruling product descriptions
+ ruling text."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.rag.embeddings import embed_text
from app.ai.rag.interfaces import CROSSDataSource, RetrievedPassage
from app.models.reference import CROSSRuling


class PostgresCROSSDataSource(CROSSDataSource):
    def __init__(self, db: Session):
        self.db = db

    def search(self, query_text: str, top_n: int = 5) -> list[RetrievedPassage]:
        query_vec = embed_text(query_text)
        stmt = (
            select(CROSSRuling)
            .order_by(CROSSRuling.embedding.cosine_distance(query_vec))
            .limit(top_n)
        )
        rows = self.db.execute(stmt).scalars().all()
        return [
            RetrievedPassage(
                source_type="cross_ruling",
                source_id=str(r.id),
                identifier=r.ruling_number,
                text=f"{r.ruling_number} (HTS {r.hts_code}) — {r.product_description}\n{r.ruling_text}",
                last_verified_at=r.last_verified_at.isoformat() if r.last_verified_at else None,
            )
            for r in rows
        ]
