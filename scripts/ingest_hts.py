"""Full-schedule USITC HTS ingest: pulls every heading/subheading from the
official hts.usitc.gov REST API and upserts into hts_references, embedding
each row for pgvector retrieval. No API key required.

Ports the fetch approach proven out in legacy_risk_prototype/refdata_live.py
(fetch_hts_duty_rate) from a single-code lookup into a full-schedule crawl.

Run on a recurring schedule (see app/celery_app.py beat schedule:
refresh-hts-reference-data, daily). Diffs source_revision against the
previously stored revision and prints an alert if the schedule changed —
wire that alert into your paging/Slack integration for a real admin alert.

    python3 scripts/ingest_hts.py
"""
import json
import ssl
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.ai.rag.embeddings import embed_texts
from app.db import SessionLocal
from app.models.reference import HTSReference

HTS_EXPORT_URL = "https://hts.usitc.gov/reststop/exportList?from=0101&to=9999&format=json&styles=true"
HTS_REVISION_URL = "https://hts.usitc.gov/reststop/currentRevision"

try:
    import certifi
    _SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    _SSL_CONTEXT = None


def _get_json(url, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": "tradescore-hts-ingest/1.0"})
    with urllib.request.urlopen(req, timeout=timeout, context=_SSL_CONTEXT) as r:
        return json.load(r)


def fetch_current_revision() -> str:
    try:
        data = _get_json(HTS_REVISION_URL)
        revision = data if isinstance(data, str) else data.get("revision", "unknown")
    except Exception:
        revision = "unknown"
    return revision[:64]


def fetch_full_schedule() -> list[dict]:
    """Full export is large (~20MB+); if the exportList endpoint changes
    shape or requires pagination in the future, this is the single place to
    update. Falls back to per-chapter search-endpoint calls (the pattern
    already proven in refdata_live.py) if the bulk export 404s."""
    try:
        return _get_json(HTS_EXPORT_URL)
    except Exception:
        rows = []
        for chapter in range(1, 100):
            try:
                chunk = _get_json(f"https://hts.usitc.gov/reststop/search?keyword={chapter:02d}")
                rows.extend(chunk)
            except Exception:
                continue
        return rows


BATCH_SIZE = 100  # rows per embedding API call and per DB commit


def upsert_rows(rows: list[dict], revision: str):
    valid_rows = [r for r in rows if r.get("htsno") and r.get("description")]

    db = SessionLocal()
    inserted, updated = 0, 0
    try:
        existing_by_code = {
            r.hts_code: r
            for r in db.query(HTSReference).filter(HTSReference.source_revision == revision).all()
        }

        for i in range(0, len(valid_rows), BATCH_SIZE):
            batch = valid_rows[i:i + BATCH_SIZE]
            texts = [f"HTS {r['htsno']}: {r['description']}" for r in batch]
            embeddings = embed_texts(texts)  # one API call per batch, not per row

            for row, embedding in zip(batch, embeddings):
                hts_code = row["htsno"]
                existing = existing_by_code.get(hts_code)

                if existing:
                    existing.description = row["description"]
                    existing.general_rate = row.get("general")
                    existing.special_rate = row.get("special")
                    existing.column2_rate = row.get("other")
                    existing.unit_of_quantity = ", ".join(row.get("units", []) or [])
                    existing.embedding = embedding
                    updated += 1
                else:
                    new_row = HTSReference(
                        hts_code=hts_code,
                        indent=row.get("indent", 0),
                        description=row["description"],
                        general_rate=row.get("general"),
                        special_rate=row.get("special"),
                        column2_rate=row.get("other"),
                        unit_of_quantity=", ".join(row.get("units", []) or []),
                        source_revision=revision,
                        embedding=embedding,
                    )
                    db.add(new_row)
                    existing_by_code[hts_code] = new_row
                    inserted += 1

            db.commit()
            print(f"  ... {min(i + BATCH_SIZE, len(valid_rows))}/{len(valid_rows)} rows processed", end="\r")
        print()
    finally:
        db.close()
    return inserted, updated


if __name__ == "__main__":
    revision = fetch_current_revision()
    print(f"USITC HTS current revision: {revision}")

    prior_revisions_path = Path(__file__).parent / ".last_hts_revision"
    if prior_revisions_path.exists() and prior_revisions_path.read_text().strip() != revision:
        print(f"ALERT: HTS schedule revision changed since last ingest "
              f"({prior_revisions_path.read_text().strip()} -> {revision}). "
              f"Wire this into an admin notification channel before production use.")
    prior_revisions_path.write_text(revision)

    rows = fetch_full_schedule()
    print(f"fetched {len(rows)} rows from USITC")
    inserted, updated = upsert_rows(rows, revision)
    print(f"ingested: {inserted} inserted, {updated} updated (revision={revision})")
