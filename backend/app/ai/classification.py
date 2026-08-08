"""RAG-grounded classification core. For each line item: retrieve top-N HTS
headings, AD/CVD scope language, CROSS rulings, and PGA triggers, then have
Claude reason over the retrieved primary-source text only.

Hard constraint from the build spec, enforced in code (not just prompted
for): every HTS suggestion and every AD/CVD flag MUST cite a specific
retrieved passage by source_id. If the model's tool-call output references
a source_id that isn't in the retrieved set for that call, the suggestion
is rejected outright and never written to hts_suggestions/adcvd_flags —
only logged (with passed_citation_check=False and a rejection_reason) so
the failure is visible for debugging, not silently dropped.

PGA flags are handled separately by the structured PGATrigger table match
(app/ai/rag/pga_provider.py) — deterministic, not Claude-generated, exactly
because the spec calls for a structured/maintained table rather than
free-text AI inference for PGA triggers.
"""
import json
import time

import anthropic
from sqlalchemy.orm import Session

from app.ai.rag.adcvd_provider import PostgresADCVDDataSource
from app.ai.rag.cross_provider import PostgresCROSSDataSource
from app.ai.rag.hts_provider import PostgresHTSDataSource
from app.ai.rag.pga_provider import PostgresPGATriggerDataSource
from app.config import get_settings
from app.models.ai_log import AICallLog
from app.models.shipment import ADCVDFlag, HTSSuggestion, LineItem, PGAFlag

settings = get_settings()

CLASSIFICATION_TOOL = {
    "name": "record_classification_suggestions",
    "description": (
        "Record up to 3 ranked HTS classification suggestions and any AD/CVD "
        "exposure flags for a shipment line item. Every suggestion MUST cite "
        "one of the retrieved source passages by its source_id — do not "
        "propose a code or flag that isn't supported by a cited passage."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "hts_suggestions": {
                "type": "array",
                "maxItems": 3,
                "items": {
                    "type": "object",
                    "properties": {
                        "hts_code": {"type": "string"},
                        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                        "rationale": {"type": "string"},
                        "citation_source_id": {"type": "string", "description": "source_id of the retrieved passage that supports this code"},
                        "citation_excerpt": {"type": "string", "description": "the specific excerpt from that passage relied on"},
                    },
                    "required": ["hts_code", "confidence", "rationale", "citation_source_id", "citation_excerpt"],
                },
            },
            "adcvd_flags": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "case_number": {"type": "string"},
                        "order_title": {"type": "string"},
                        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                        "citation_source_id": {"type": "string"},
                        "scope_citation": {"type": "string", "description": "exact scope excerpt this line item appears to match"},
                    },
                    "required": ["case_number", "order_title", "confidence", "citation_source_id", "scope_citation"],
                },
            },
        },
        "required": ["hts_suggestions", "adcvd_flags"],
    },
}


def classify_line_item(db: Session, line_item: LineItem, tenant_id) -> dict:
    hts_passages = PostgresHTSDataSource(db).search(line_item.description, top_n=5)
    cross_passages = PostgresCROSSDataSource(db).search(line_item.description, top_n=3)
    adcvd_passages = PostgresADCVDDataSource(db).search(
        line_item.description, country=line_item.country_of_origin, top_n=5
    )
    retrieval_passages = hts_passages + cross_passages + adcvd_passages
    by_source_id = {p.source_id: p for p in retrieval_passages}

    if not retrieval_passages:
        # No grounding data available at all: do not let the model guess.
        return {"hts_suggestions": [], "adcvd_flags": [], "pga_flags": _pga_flags(db, line_item)}

    context_block = "\n\n".join(
        f"[source_id={p.source_id} type={p.source_type} id={p.identifier}"
        f"{' last_verified=' + p.last_verified_at if p.last_verified_at else ''}]\n{p.text}"
        for p in retrieval_passages
    )

    request_payload = {
        "model": settings.ANTHROPIC_MODEL,
        "max_tokens": 4096,
        "tools": [CLASSIFICATION_TOOL],
        "tool_choice": {"type": "tool", "name": "record_classification_suggestions"},
        "messages": [{
            "role": "user",
            "content": (
                "You are assisting a licensed U.S. customs broker. Your output is a "
                "SUGGESTION for the broker to review — you are not making a binding "
                "classification determination.\n\n"
                "Line item to classify:\n"
                f"Description: {line_item.description}\n"
                f"Quantity: {line_item.quantity} {line_item.unit_of_measure or ''}\n"
                f"Country of origin: {line_item.country_of_origin}\n\n"
                "Retrieved primary-source passages (HTS legal text, CBP CROSS "
                "rulings, AD/CVD order scope language) — you may ONLY suggest an "
                "HTS code or AD/CVD flag if it is directly supported by one of "
                "these passages, cited by its source_id. If none of the passages "
                "support a confident suggestion, return fewer (or zero) "
                "suggestions rather than guessing from general knowledge.\n\n"
                f"{context_block}"
            ),
        }],
    }

    start = time.monotonic()
    client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
    response = client.messages.create(**request_payload)
    latency_ms = int((time.monotonic() - start) * 1000)

    tool_use = next((b for b in response.content if b.type == "tool_use"), None)
    raw_output = tool_use.input if tool_use else {"hts_suggestions": [], "adcvd_flags": []}

    accepted_hts, rejected = [], []
    for i, s in enumerate(raw_output.get("hts_suggestions", [])[:3]):
        passage = by_source_id.get(s.get("citation_source_id"))
        if passage is None or passage.source_type not in ("hts_reference", "cross_ruling"):
            rejected.append(("hts_suggestion", s, "citation_source_id not in retrieved set"))
            continue
        accepted_hts.append({
            "rank": i + 1,
            "hts_code": s["hts_code"],
            "confidence": s["confidence"],
            "rationale": s["rationale"],
            "citation_source_type": passage.source_type,
            "citation_source_id": passage.source_id,
            "citation_excerpt": s["citation_excerpt"],
        })

    accepted_adcvd = []
    for s in raw_output.get("adcvd_flags", []):
        passage = by_source_id.get(s.get("citation_source_id"))
        if passage is None or passage.source_type != "adcvd_order":
            rejected.append(("adcvd_flag", s, "citation_source_id not in retrieved set"))
            continue
        accepted_adcvd.append({
            "case_number": s["case_number"],
            "order_title": s["order_title"],
            "scope_citation": s["scope_citation"],
            "adcvd_order_id": passage.source_id,
            "confidence": s["confidence"],
        })

    db.add(AICallLog(
        tenant_id=tenant_id,
        line_item_id=line_item.id,
        call_type="hts_classification",
        model=settings.ANTHROPIC_MODEL,
        retrieved_context=_json_safe([p.__dict__ for p in retrieval_passages]),
        request_payload=_json_safe(request_payload),
        response_payload=_json_safe(response.model_dump()),
        passed_citation_check=(len(rejected) == 0),
        rejection_reason="; ".join(f"{kind}: {reason}" for kind, _, reason in rejected) or None,
        input_tokens=response.usage.input_tokens,
        output_tokens=response.usage.output_tokens,
        latency_ms=latency_ms,
    ))
    db.flush()

    return {
        "hts_suggestions": accepted_hts,
        "adcvd_flags": accepted_adcvd,
        "pga_flags": _pga_flags(db, line_item),
    }


def _pga_flags(db: Session, line_item: LineItem) -> list[dict]:
    """PGA flags come from the structured PGATrigger table, not from
    Claude's free-text output — deterministic and admin-maintained per spec."""
    matches = PostgresPGATriggerDataSource(db).match(line_item.description, hts_code=None)
    flags = []
    for m in matches:
        agency, requirement = m.identifier.split(": ", 1)
        flags.append({
            "agency": agency,
            "requirement": requirement,
            "triggering_language": line_item.description,
            "pga_trigger_id": m.source_id,
        })
    return flags


def persist_classification(db: Session, line_item: LineItem, tenant_id, result: dict):
    for s in result["hts_suggestions"]:
        db.add(HTSSuggestion(tenant_id=tenant_id, line_item_id=line_item.id, **s))
    for f in result["adcvd_flags"]:
        db.add(ADCVDFlag(tenant_id=tenant_id, line_item_id=line_item.id, **f))
    for f in result["pga_flags"]:
        db.add(PGAFlag(tenant_id=tenant_id, line_item_id=line_item.id, **f))
    db.flush()


def _json_safe(obj):
    return json.loads(json.dumps(obj, default=str))
