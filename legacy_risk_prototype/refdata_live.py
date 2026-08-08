"""Live reference-data adapters: Tier 1 of the real-data integration plan.

Both fetchers are batch/refresh operations, not per-shipment calls — the
scoring engine must stay synchronous and fast, so live data is pulled on a
schedule (via refresh_reference_data.py) into local JSON caches, and refdata.py
loads those caches at import time if present. Same pattern as the
ANTHROPIC_API_KEY pluggability in agent.py: works with zero credentials
(falls back to the synthetic tables), improves the moment real access exists.
"""
import json
import re
import ssl
import urllib.parse
import urllib.request

HTS_SEARCH_URL = "https://hts.usitc.gov/reststop/search?keyword={}"
CSL_SEARCH_URL = "https://data.trade.gov/consolidated_screening_list/v1/search"

_PCT_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*%\s*$")

# Some python.org macOS framework builds ship without root certs wired into
# the default SSL context (curl works via the system store; urllib doesn't).
# Use certifi's bundle when present rather than disabling verification.
try:
    import certifi
    _SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    _SSL_CONTEXT = None


def _get_json(url, headers=None, timeout=15):
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout, context=_SSL_CONTEXT) as r:
        return json.load(r)


def parse_ad_valorem(rate_str):
    """Parse a USITC 'general' duty-rate string into a fraction (0.034 for
    '3.4%'), or None if it isn't a pure ad valorem rate (e.g. 'Free' -> 0.0,
    but compound/specific rates like '$1.90/kg + 3.9%' can't be reduced to a
    single percentage without a per-kg conversion, so they're left None
    rather than silently mis-scored)."""
    if rate_str is None:
        return None
    s = rate_str.strip()
    if s.lower() == "free":
        return 0.0
    m = _PCT_RE.match(s)
    if m:
        return float(m.group(1)) / 100
    return None


def fetch_hts_duty_rate(hs_code):
    """Query the USITC HTS REST API for the current general (MFN) duty rate
    on hs_code (e.g. '8517.13'). Returns a fraction or None on no-match /
    non-ad-valorem rate / network failure. No API key required."""
    try:
        rows = _get_json(HTS_SEARCH_URL.format(urllib.parse.quote(hs_code)))
    except Exception:
        return None
    for row in rows:
        if row.get("htsno", "").startswith(hs_code) and row.get("general") is not None:
            return parse_ad_valorem(row["general"])
    return None


def refresh_hts_duty_rates(hs_codes, out_path="data/hts_duty_rates.json"):
    """Batch-refresh duty rates for every HS code the engine knows about and
    write them to a local cache. Run this periodically (daily/weekly), not
    per-shipment."""
    rates = {}
    for code in hs_codes:
        rate = fetch_hts_duty_rate(code)
        if rate is not None:
            rates[code] = rate
    with open(out_path, "w") as f:
        json.dump(rates, f, indent=2, sort_keys=True)
    return rates


def fetch_csl_matches(name, api_key, timeout=15):
    """Query the Consolidated Screening List (OFAC SDN, BIS Entity List/DPL,
    State DDTC, etc.) for name. Requires a free api.data.gov-issued
    subscription key (register at https://developer.trade.gov/) since the
    endpoint 401s without one — unlike USITC HTS this one is gated."""
    if not api_key:
        return []
    url = f"{CSL_SEARCH_URL}?q={urllib.parse.quote(name)}&api_key={api_key}"
    try:
        data = _get_json(url)
    except Exception:
        return []
    return [
        dict(name=r.get("name"), list=r.get("source"), country=r.get("country"),
             reason="; ".join(r.get("remarks_multi", []) or [r.get("remarks", "")]))
        for r in data.get("results", [])
    ]


def refresh_denied_parties(entity_names, api_key, out_path="data/denied_parties_live.json"):
    """Batch-refresh screening hits for a known set of entity names (e.g.
    everyone currently in the Entity Master) and cache them locally. Returns
    an empty list (and writes nothing) if no api_key is configured, so
    refdata.py's fallback to the synthetic DENIED_PARTIES kicks in untouched."""
    if not api_key:
        return []
    hits = []
    seen = set()
    for name in entity_names:
        for hit in fetch_csl_matches(name, api_key):
            key = (hit["name"], hit["list"])
            if key not in seen:
                seen.add(key)
                hits.append(hit)
    with open(out_path, "w") as f:
        json.dump(hits, f, indent=2, sort_keys=True)
    return hits
