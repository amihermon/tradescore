"""Structured extraction: parties, value, incoterms, line-item table — via
Claude tool use. This step produces facts about the document, not
classifications; no citation requirement applies here (that's enforced
downstream in classification.py)."""
import json
import time

import anthropic

from app.config import get_settings
from app.models.ai_log import AICallLog

settings = get_settings()

EXTRACTION_TOOL = {
    "name": "record_shipment_extraction",
    "description": "Record structured shipment data extracted from a supply-chain document.",
    "input_schema": {
        "type": "object",
        "properties": {
            "importer_of_record": {"type": ["string", "null"]},
            "seller": {"type": ["string", "null"]},
            "buyer": {"type": ["string", "null"]},
            "incoterms": {"type": ["string", "null"]},
            "total_value": {"type": ["number", "null"]},
            "currency": {"type": "string", "default": "USD"},
            "line_items": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "description": {"type": "string"},
                        "quantity": {"type": ["number", "null"]},
                        "unit_of_measure": {"type": ["string", "null"]},
                        "unit_price": {"type": ["number", "null"]},
                        "country_of_origin": {"type": ["string", "null"], "description": "ISO 3166-1 alpha-2"},
                    },
                    "required": ["description"],
                },
            },
        },
        "required": ["line_items"],
    },
}


def extract_shipment_data(document_text: str, db, tenant_id, shipment_id=None) -> dict:
    """Returns the extracted dict and logs the full call to ai_call_logs."""
    client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
    request_payload = {
        "model": settings.ANTHROPIC_MODEL,
        "max_tokens": 4096,
        "tools": [EXTRACTION_TOOL],
        "tool_choice": {"type": "tool", "name": "record_shipment_extraction"},
        "messages": [{
            "role": "user",
            "content": (
                "Extract shipment data from the following supply-chain document "
                "(commercial invoice, packing list, bill of lading, or similar). "
                "Only extract what is explicitly present; use null for anything not "
                "stated. Do not infer HTS codes or classifications here — that is a "
                "separate step.\n\n---\n" + document_text
            ),
        }],
    }

    start = time.monotonic()
    response = client.messages.create(**request_payload)
    latency_ms = int((time.monotonic() - start) * 1000)

    tool_use = next((b for b in response.content if b.type == "tool_use"), None)
    extracted = tool_use.input if tool_use else {"line_items": []}

    db.add(AICallLog(
        tenant_id=tenant_id,
        line_item_id=None,
        call_type="extraction",
        model=settings.ANTHROPIC_MODEL,
        retrieved_context={},
        request_payload=_json_safe(request_payload),
        response_payload=_json_safe(response.model_dump()),
        passed_citation_check=True,  # not applicable to extraction; no classification claim is made
        input_tokens=response.usage.input_tokens,
        output_tokens=response.usage.output_tokens,
        latency_ms=latency_ms,
    ))
    db.flush()
    return extracted


def _json_safe(obj):
    return json.loads(json.dumps(obj, default=str))
