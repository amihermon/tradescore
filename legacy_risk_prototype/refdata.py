"""Static reference tables for the prototype.

In production these would be licensed/updated feeds (seizure statistics,
consolidated screening lists, market benchmarks). Here they are frozen
synthetic tables so the engine is fully self-contained and deterministic.

Two of these tables have a live path: if data/hts_duty_rates.json or
data/denied_parties_live.json exist (written by refresh_reference_data.py via
refdata_live.py), their contents are merged in below. Absent those files,
everything here is exactly as synthetic as before.
"""
import json
import os
from datetime import date

TODAY = date(2026, 7, 24)

# HS catalog. drug_cover / arms_risk are 0..1 weightings derived (in production)
# from historical seizure data by category.
HS = {
    "0803.90": dict(desc="Bananas, fresh", keywords={"bananas", "fresh", "fruit", "plantains"},
                    density=280, usd_per_kg=0.9, drug_cover=0.90, arms_risk=0.0,
                    requires_license=False, producers={"EC", "CO", "GT", "CR", "HN"}),
    "0901.11": dict(desc="Coffee, not roasted, not decaffeinated", keywords={"coffee", "beans", "green", "arabica", "unroasted"},
                    density=610, usd_per_kg=4.2, drug_cover=0.85, arms_risk=0.0,
                    requires_license=False, producers={"BR", "CO", "VN", "ET", "PE"}),
    "6907.21": dict(desc="Ceramic tiles, water absorption <= 0.5%", keywords={"ceramic", "tiles", "porcelain", "flooring", "tile"},
                    density=2100, usd_per_kg=1.1, drug_cover=0.80, arms_risk=0.0,
                    requires_license=False, producers={"CN", "IT", "ES", "MX", "TR"}),
    "8409.91": dict(desc="Parts for spark-ignition engines", keywords={"engine", "parts", "pistons", "valves", "automotive"},
                    density=1500, usd_per_kg=14.0, drug_cover=0.60, arms_risk=0.20,
                    requires_license=False, producers={"DE", "JP", "CN", "US", "MX"}),
    "8479.89": dict(desc="Machines and mechanical appliances n.e.s.", keywords={"machinery", "mechanical", "appliance", "industrial", "machine"},
                    density=800, usd_per_kg=12.0, drug_cover=0.55, arms_risk=0.30,
                    requires_license=False, producers={"CN", "DE", "IT", "JP", "KR"}),
    "9503.00": dict(desc="Toys; scale models; puzzles", keywords={"toys", "puzzles", "models", "dolls", "games"},
                    density=160, usd_per_kg=6.5, drug_cover=0.50, arms_risk=0.0,
                    requires_license=False, producers={"CN", "VN", "MX"}),
    "6109.10": dict(desc="T-shirts, knitted, of cotton", keywords={"shirts", "t-shirts", "cotton", "knitted", "apparel", "garments"},
                    density=250, usd_per_kg=8.0, drug_cover=0.30, arms_risk=0.0,
                    requires_license=False, producers={"BD", "VN", "CN", "IN", "HN"}),
    "3926.90": dict(desc="Articles of plastics n.e.s.", keywords={"plastic", "articles", "housewares", "containers", "fittings"},
                    density=300, usd_per_kg=4.0, drug_cover=0.45, arms_risk=0.0,
                    requires_license=False, producers={"CN", "VN", "TW", "MX"}),
    "9401.61": dict(desc="Seats with wooden frames, upholstered", keywords={"seats", "chairs", "furniture", "wooden", "upholstered"},
                    density=240, usd_per_kg=5.0, drug_cover=0.50, arms_risk=0.0,
                    requires_license=False, producers={"CN", "VN", "MY", "PL"}),
    "7326.90": dict(desc="Articles of iron or steel n.e.s.", keywords={"steel", "iron", "brackets", "machined", "fabricated", "metal"},
                    density=2600, usd_per_kg=3.2, drug_cover=0.30, arms_risk=0.40,
                    requires_license=False, producers={"CN", "IN", "TR", "DE", "TW"}),
    "9013.10": dict(desc="Telescopic sights for arms; periscopes", keywords={"telescopic", "sights", "scopes", "optics", "riflescope"},
                    density=400, usd_per_kg=180.0, drug_cover=0.10, arms_risk=0.90,
                    requires_license=True, producers={"DE", "US", "JP", "PH"}),
    "9305.20": dict(desc="Parts of shotguns or rifles", keywords={"shotgun", "rifle", "parts", "barrels", "receivers"},
                    density=1900, usd_per_kg=95.0, drug_cover=0.05, arms_risk=1.0,
                    requires_license=True, producers={"US", "IT", "TR", "BR"}),
    "8517.13": dict(desc="Smartphones", keywords={"smartphones", "phones", "mobile", "handsets"},
                    density=350, usd_per_kg=120.0, drug_cover=0.15, arms_risk=0.0,
                    requires_license=False, producers={"CN", "VN", "IN", "KR"}),
}

# duty_rate: real MFN ad valorem rate from USITC HTS, merged in if
# data/hts_duty_rates.json exists (see refresh_reference_data.py); None
# means "not yet refreshed" and the duty-delta fraud criterion skips it.
for _hs in HS.values():
    _hs.setdefault("duty_rate", None)
if os.path.exists("data/hts_duty_rates.json"):
    with open("data/hts_duty_rates.json") as _f:
        for _code, _rate in json.load(_f).items():
            if _code in HS:
                HS[_code]["duty_rate"] = _rate

# Country risk weightings (0..1) from synthetic seizure statistics.
COUNTRY_DRUG_RISK = {
    "CO": 0.90, "EC": 0.85, "MX": 0.85, "PE": 0.80, "VE": 0.80,
    "GT": 0.70, "PA": 0.70, "DO": 0.60, "BR": 0.50, "HN": 0.60,
    "BE": 0.45, "NL": 0.40, "CN": 0.35, "TR": 0.30, "CR": 0.45,
}

# Plausible transshipment hops per origin (very simplified lane model).
COMMON_LANES = {
    "CN": {"KR", "SG", "TW", "JP"}, "VN": {"SG", "CN", "MY"},
    "BD": {"SG", "LK", "MY"}, "IN": {"LK", "SG", "AE"},
    "EC": {"PA", "CO"}, "CO": {"PA"}, "BR": {"PA", "DO"},
    "PE": {"PA", "MX"}, "GT": {"MX"}, "HN": {"MX", "GT"},
    "DE": {"NL", "BE"}, "IT": {"ES", "NL"}, "ES": {"NL"}, "TR": {"ES", "IT"},
    "MX": set(), "CR": {"PA"}, "MY": {"SG"}, "PL": {"DE", "NL"},
    "JP": {"KR"}, "KR": {"JP"}, "TW": {"KR", "JP"}, "PH": {"TW", "SG"},
    "ET": {"AE", "LK"},
}

# Consolidated denied party list (synthetic OFAC SDN / BIS Entity List / DPL).
DENIED_PARTIES = [
    dict(name="Meridian Optics Trading FZE", list="BIS Entity List", country="AE",
         reason="Diversion of dual-use optics to embargoed end users"),
    dict(name="Vulcan Components S.A.", list="OFAC SDN", country="PA",
         reason="Procurement network for sanctioned arms broker"),
    dict(name="Kestrel Precision Industries Ltd", list="BIS Denied Persons List", country="TR",
         reason="Prior export control violations"),
]

# Live CSL hits (see refresh_reference_data.py) are additive, not a
# replacement — the synthetic entries stay so the demo dataset still trips
# them regardless of whether a live refresh has ever run.
if os.path.exists("data/denied_parties_live.json"):
    with open("data/denied_parties_live.json") as _f:
        DENIED_PARTIES.extend(json.load(_f))

# Consignees holding a valid FFL / ATF import permit (synthetic registry).
LICENSED_IMPORTERS = {
    "Blue Ridge Sporting Arms Inc",
    "Great Lakes Defense Supply LLC",
}

# Duty and entry thresholds relevant to under-invoicing patterns.
DE_MINIMIS_USD = 800
INFORMAL_ENTRY_USD = 2500
