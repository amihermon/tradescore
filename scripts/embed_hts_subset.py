"""Embeds a representative subset of already-ingested hts_references rows
with real Voyage embeddings, respecting a low (free-tier) rate limit.

Use this when scripts/ingest_hts.py has already populated hts_references
(with placeholder zero-vector embeddings, e.g. because it ran before an
embeddings API key was configured) and you want a working RAG demo without
waiting hours for a full 85k-row re-embed under a 3 RPM free-tier cap.

Not a substitute for a full re-embed — see scripts/ingest_hts.py, which
already batches embedding calls (100 rows/request) and should be re-run in
full once your embeddings provider account has a standard rate limit.

    python3 scripts/embed_hts_subset.py
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.ai.rag.embeddings import embed_texts
from app.db import SessionLocal
from app.models.reference import HTSReference

# Chapters/headings referenced by the sample AD-CVD/CROSS/PGA data seeded in
# seed_sample_reference_data.py, so a real end-to-end retrieval demo works
# for those specific line items, plus a broader spread for general variety.
PRIORITY_PREFIXES = ["7317", "7604", "7608", "6109", "8517", "3304", "0402", "4407"]
TOTAL_ROWS = 500
BATCH_SIZE = 100
SECONDS_BETWEEN_BATCHES = 21  # 3 requests/minute free-tier cap -> >20s spacing


def pick_subset(db) -> list[HTSReference]:
    rows: list[HTSReference] = []
    seen_ids = set()

    for prefix in PRIORITY_PREFIXES:
        matches = db.query(HTSReference).filter(HTSReference.hts_code.like(f"{prefix}%")).all()
        for r in matches:
            if r.id not in seen_ids:
                rows.append(r)
                seen_ids.add(r.id)

    if len(rows) < TOTAL_ROWS:
        all_rows = db.query(HTSReference).order_by(HTSReference.hts_code).all()
        stride = max(1, len(all_rows) // (TOTAL_ROWS - len(rows) + 1))
        for r in all_rows[::stride]:
            if len(rows) >= TOTAL_ROWS:
                break
            if r.id not in seen_ids:
                rows.append(r)
                seen_ids.add(r.id)

    return rows[:TOTAL_ROWS]


def main():
    db = SessionLocal()
    try:
        subset = pick_subset(db)
        print(f"embedding {len(subset)} representative HTS rows (priority: {', '.join(PRIORITY_PREFIXES)}, plus a spread)")

        for i in range(0, len(subset), BATCH_SIZE):
            batch = subset[i:i + BATCH_SIZE]
            texts = [f"HTS {r.hts_code}: {r.description}" for r in batch]
            embeddings = embed_texts(texts)
            for row, embedding in zip(batch, embeddings):
                row.embedding = embedding
            db.commit()
            print(f"  ... {min(i + BATCH_SIZE, len(subset))}/{len(subset)} embedded")
            if i + BATCH_SIZE < len(subset):
                time.sleep(SECONDS_BETWEEN_BATCHES)

        print(f"done: {len(subset)} rows now have real embeddings; remainder are still zero-vector "
              f"until you re-run scripts/ingest_hts.py under a standard-rate-limit account")
    finally:
        db.close()


if __name__ == "__main__":
    main()
