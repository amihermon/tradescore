# Cargo Risk Triage — scoring engine prototype

Prototype of the three-category scoring engine and AI research workflow from the
design doc, plus a minimal officer dashboard. Zero dependencies: Python 3.10+
standard library only.

## Run it

```
python3 main.py
```

That generates a synthetic ACE-shaped world (139 shipments, corporate registry,
adverse media corpus, prior enforcement history), runs the full pipeline, prints
a summary, demonstrates the officer feedback loop, and writes:

- `data/results.json` — every shipment with full score breakdowns, revisions, dossiers
- `dashboard.html` — self-contained dashboard, open in any browser

Optional: set `ANTHROPIC_API_KEY` and the agent's dossier summaries are written
by an LLM instead of the deterministic template. Everything else is identical.

## Files

| File | What it is |
|---|---|
| `refdata.py` | Reference tables (HS catalog, country risk, lanes, denied parties, licenses); mostly synthetic, with two fields swappable for live data (see below) |
| `refdata_live.py` | Live adapters: USITC HTS duty rates (no key needed) and Consolidated Screening List hits (needs a free trade.gov key) |
| `refresh_reference_data.py` | Batch job that pulls both into `data/*.json` caches; run on a schedule, not per-shipment |
| `datagen.py` | Synthetic world generator with seeded drug / arms / fraud anomalies |
| `entities.py` | Entity Master: normalization, probabilistic record linkage, history, time-decayed repeat-offender adjustment |
| `scoring.py` | The three category scorers; every criterion returns points + explanation + source |
| `agent.py` | Six-step research workflow producing a fully sourced dossier; selective triggering; pluggable LLM synthesis |
| `pipeline.py` | Orchestration, immutable score revisions, thresholds, disposition writeback |
| `dashboard.py` | Generates the standalone HTML dashboard |
| `main.py` | Runs the whole thing end to end |

## How it maps to the design doc

- **Three independent 0-100 scores, never blended.** Each category flags on its
  own threshold (70); a composite average threshold (55) exists as a separate
  check. See `scoring.py`.
- **Transparency is the data model.** A score is literally the sum of visible
  components, each carrying an officer-readable explanation and a source tag.
  The dashboard renders this as the breakdown, not a black-box number.
- **Immutable score revisions.** Rev 1 is computed at filing; if an agent
  dossier lands, rev 2 is appended with a reason and engine version. Nothing is
  overwritten, which is what makes the audit trail defensible.
- **Selective agent triggering.** Research runs only for: no registry match,
  entity under six months old, behavioral flag on the shipment, or shared
  address/phone/agent with a flagged entity. Dossiers are cached per entity.
  On this dataset that means 14 dossiers across 139 shipments, not 139.
- **The agent gathers, never decides.** Its output is evidence with sources; its
  only score influence is a small capped component ("AI agent research signal",
  max 12) that is itself visible in the breakdown.
- **Record linkage catches shells.** "PC Imports Group LLC" and "Crestline Trade
  Partners LLC" resolve to the same Entity Master record as "Pacific Crest
  Imports LLC" through name similarity plus shared address/phone/agent, so the
  cluster's prior violations follow all three names.
- **Feedback loop.** `Pipeline.record_disposition()` writes officer dispositions
  back to the Entity Master and a feedback log (the future training set), and
  the repeat-offender adjustment moves immediately. `main.py` demos this.
- **CV layer is stubbed by design.** It appears in every breakdown as an
  explicit 0-point component so officers see the signal is absent, and the
  interface exists for when scanner imagery integration is built.

## What is synthetic vs real

All data sources are synthetic stand-ins with the same shape as the real ones:
the corporate registry stands in for OpenCorporates / Secretary of State, the
screening list for the OFAC/BIS consolidated list, the media corpus for a news
API, revenue estimates for D&B. Swapping each stub for a live source is an
isolated change inside `agent.py` / `refdata.py` and does not touch the engine.

Two are live today. Run `python3 refresh_reference_data.py`, then `python3
main.py`:

- **HS duty rates** — pulled from the real USITC Harmonized Tariff Schedule
  (no key required). Feeds a new `scoring.py` criterion, "Duty evasion
  exposure": the actual dollar amount of duty an entry would avoid at the
  real MFN rate if its declared value is a lowball. This is a genuine
  fraud-ranking signal, not synthetic — on the current demo data it fires at
  $521–$15,093 per flagged shipment.
- **Denied-party screening** — the Consolidated Screening List API (OFAC
  SDN / BIS Entity List / DPL / DDTC) merges into `DENIED_PARTIES` if
  `TRADE_GOV_API_KEY` is set (free key: https://developer.trade.gov/).
  Without it, the synthetic entries are unaffected.

Everything else (corporate registry, adverse media, revenue estimates,
country/HS risk weightings) is still synthetic.

Not for operational use. Weights and thresholds here are illustrative and would
be fit against real seizure/disposition data before any deployment.
