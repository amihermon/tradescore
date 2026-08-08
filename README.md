# Customs Compliance Translation Platform

Multi-tenant SaaS for licensed U.S. customs brokerages. Ingests messy
supply-chain documents, extracts shipment data, suggests HTS classifications
and PGA/AD-CVD flags grounded in real government data, and hands
broker-approved entry data off to the brokerage's existing filing platform
(CargoWise, Descartes, or an in-house system).

## Non-negotiable design principle

**This system produces suggestions for a licensed human broker to review and
approve. It does not autonomously determine or file classifications.**
Licensed customs brokers carry personal and financial liability under 19 CFR
111 and 19 USC 1592 for what gets filed. Every screen, API response, and
piece of copy in this codebase says "suggested, pending broker review," never
"determined" or "confirmed." Every workflow that touches a classification,
PGA flag, or AD/CVD flag has a mandatory approve/override step
(`app/api/shipments.py`), and every override requires a stored reason. There
is no one-click auto-file path anywhere in this codebase.

## Architecture

```
backend/app/
  models/          SQLAlchemy models — the normalized "shipment entry" data model
  schemas/         Pydantic API contracts
  auth/            JWT auth + ORM-level tenant-scoping (TENANT_SCOPED_TABLES filter)
  api/             FastAPI routers: auth, shipments, integration, ingestion, admin, audit, client_portal
  integration/      <- Priority 1: adapter pattern to existing broker platforms
    adapters/        base.py (ExportAdapter, EntryFilingAdapter stub), flatfile.py
                      (CargoWise/Descartes CSV/XLSX), webhook.py (generic REST)
  ingestion/       Email (IMAP) + manual portal intake, PDF/OCR extraction
  ai/
    extraction.py    Claude tool-use structured extraction
    classification.py RAG-grounded HTS/AD-CVD suggestion with mandatory citation enforcement
    risk.py          Deterministic risk-rating rollup for the dashboard risk panel
    rag/             Swappable data-source interfaces (HTS/AD-CVD/CROSS/PGA)
  celery_app.py    Async job wiring (ingestion polling, AI calls, scheduled HTS refresh)
frontend/          Next.js broker dashboard + client portal
scripts/
  ingest_hts.py               Live USITC HTS full-schedule ingest (real data, no key needed)
  seed_sample_reference_data.py  SAMPLE AD/CVD orders, CROSS rulings, PGA triggers (dev only)
  init_db.py                  Dev DB bootstrap (tables + pgvector extension + demo tenant)
legacy_risk_prototype/  A prior, unrelated CBP-officer risk-scoring prototype from
                        this same directory, kept for reference. Not part of this
                        platform; its USITC HTS fetch approach was ported into
                        scripts/ingest_hts.py.
```

## Running it locally

```
cp .env.example .env        # fill in ANTHROPIC_API_KEY, VOYAGE_API_KEY at minimum
docker compose up --build
python3 scripts/init_db.py                     # tables + pgvector + demo tenant/admin
python3 scripts/ingest_hts.py                  # real USITC HTS data
python3 scripts/seed_sample_reference_data.py  # SAMPLE AD/CVD + CROSS + PGA data
```

Backend: http://localhost:8000/docs · Frontend: http://localhost:3000
Demo login: `admin@demo-brokerage.example` / `changeme`

## Priority order this was built in (per scope decision)

1. **Integration layer** — adapters to existing broker platforms, built first because a
   working AI core is worthless if a brokerage can't get data in or out of the systems
   they already file through.
2. **Broker dashboard** — built against the schemas the integration layer established.
3. **Ingestion** — email + manual portal, both writing to `raw_intakes` before any AI touches the data.
4. **AI extraction + classification core** — Claude tool use, RAG-grounded, citation-enforced.
5. **PGA tripwire / AD-CVD engine** — structured trigger table + scope-language retrieval.
6. **Client-facing translation layer** — read-only, per-shipment-gated natural-language view.

## Non-goals for this build phase

- **No direct CBP ABI/ACE filing.** Becoming a certified ABI filer requires its own CBP
  certification, testing, and bond/license infrastructure independent of this software.
  `app/integration/adapters/base.py::EntryFilingAdapter` is the marked extension point for
  this later, either via a partnership with an already-certified platform or by pursuing
  filer certification separately. It raises `NotImplementedError` and must stay that way
  until that infrastructure exists.
- **No workflow files or transmits without a recorded human approval.** Every export
  route (`app/api/integration.py`) checks `review_status == APPROVED` — a state that is
  only ever reached through the per-line-item broker approval endpoint
  (`app/api/shipments.py::approve_line_item`) — before invoking an adapter.
- **No unsourced AI classification.** `app/ai/classification.py` rejects (and logs, but
  does not persist) any HTS suggestion or AD/CVD flag whose citation doesn't resolve to
  an actually-retrieved passage. This is enforced in code, not just prompted for.

## Data grounding: from sample to production

The retrieval layer (`app/ai/rag/interfaces.py`) is built so the underlying data source
for each grounding table can be swapped without touching the classification pipeline.
Current state per source:

| Source | Current state | What's needed for production |
|---|---|---|
| **HTS legal text** (`hts_references`) | **Live.** `scripts/ingest_hts.py` pulls the full schedule from `hts.usitc.gov`'s public REST API, no key required. Run on a schedule (wired into `celery_app.py` beat, daily) — it diffs the USITC revision tag and prints an alert on change; wire that into real paging before production. | Point the alert at a real notification channel. Confirm the bulk `exportList` endpoint shape against USITC's current API (it can change without notice); the script falls back to per-chapter search calls if it does. |
| **AD/CVD orders** (`adcvd_orders`) | **Sample only** (`scripts/seed_sample_reference_data.py` — 3 illustrative orders). Commerce/ITA and Federal Register don't expose a single clean bulk API the way USITC does. | Either license a trade-compliance data vendor's AD/CVD feed, or build a scraper/parser against Commerce's ITA ADCVD search and Federal Register's API for order scope language, keeping `last_verified_at` current. This is flagged as something the buyer's team or a trade-compliance data vendor needs to resolve before real filings — do not go live on the sample data. |
| **CBP CROSS rulings** (`cross_rulings`) | **Sample only** (3 illustrative rulings). CROSS has a public web search UI but no documented bulk API. | Build a scraper against CROSS's search interface (respecting its terms of use) or license a vendor feed (several trade-compliance vendors already mirror CROSS). Ingest ruling text + product description for embedding. |
| **PGA triggers** (`pga_triggers`) | **Sample only** (5 illustrative rules across FDA/USDA-APHIS/CPSC/EPA), but the table and admin CRUD (`app/api/admin.py`) are fully built — this is meant to be a living, brokerage-maintained dataset, not a one-time load. | Seed a broader initial set from CBP's own PGA reference materials and each agency's import-requirement pages, then rely on the admin UI for brokers' compliance staff to extend it as new products/rules come up. |
| **Embeddings** (pgvector on all of the above) | Uses Voyage AI (`voyage-3`) if `VOYAGE_API_KEY` is set; returns a zero vector otherwise so retrieval doesn't error but also doesn't rank meaningfully. | Set `VOYAGE_API_KEY` (or swap `app/ai/rag/embeddings.py` for whatever embedding provider the buyer already has a contract with) before relying on retrieval quality. |

**Do not deploy this platform against real filings until the AD/CVD, CROSS, and PGA
sources above are backed by a real feed.** The sample data exists so the pipeline,
citation-enforcement, and dashboard can be exercised end-to-end in development.

## Security / compliance posture

- Tenant isolation is enforced at the ORM query level (`app/auth/security.py::get_tenant_db`),
  not just in route handlers — every query against a tenant-owned table is auto-filtered.
- Every override, approval, PGA/AD-CVD acknowledgment, and export writes an immutable row to
  `audit_log_entries` (`app/models/audit.py`) — this is a compliance feature, not optional
  logging, and the audit view is exportable (`GET /audit/export.csv`) for CBP evidence of
  reasonable care.
- Every Claude API call (extraction and classification) is logged in full — request, response,
  retrieved context, model version, citation-check result — in `ai_call_logs`.
- Documents are stored server-side-encrypted in S3-compatible storage
  (`app/ingestion/storage.py`); set real KMS-backed encryption at the bucket level in
  production, this app-level flag is a minimum, not a substitute.
- SOC 2 readiness (least-privilege service accounts, secrets management, structured access
  logging) is an operational/infra concern layered on top of this codebase, not something
  code alone provides — treat the audit log and RBAC (`UserRole`) as the starting point.
