"""Generates a synthetic but ACE-shaped world: a corporate registry, adverse
media corpus, prior enforcement history, and ~150 import shipments with
seeded anomalies of each category (drug, arms, fraud) plus clean traffic.

Everything is seeded, so runs are reproducible.
"""
import json
import random
from datetime import timedelta

from refdata import HS, COMMON_LANES, TODAY

R = random.Random(20260724)

US_PORTS = ["Los Angeles/Long Beach", "New York/Newark", "Savannah", "Houston", "Seattle/Tacoma"]

FOREIGN_SHIPPERS = [
    # name, country, city
    ("Hangzhou Brightline Ceramics Co Ltd", "CN", "Hangzhou"),
    ("Shenzhen Novapack Plastics Ltd", "CN", "Shenzhen"),
    ("Qingdao Ironworks Fabrication Co", "CN", "Qingdao"),
    ("Guangzhou Playtime Toys Mfg", "CN", "Guangzhou"),
    ("Saigon Garment Export JSC", "VN", "Ho Chi Minh City"),
    ("Hanoi Woodcraft Furniture Co", "VN", "Hanoi"),
    ("Dhaka Knitwear Collective Ltd", "BD", "Dhaka"),
    ("Andes Verde Export SAC", "PE", "Lima"),
    ("Cafetales del Eje S.A.S.", "CO", "Medellin"),
    ("Bananera Costa Dorada S.A.", "EC", "Guayaquil"),
    ("Frutas del Istmo S.A.", "GT", "Guatemala City"),
    ("Stuttgart Praezision GmbH", "DE", "Stuttgart"),
    ("Officine Meccaniche Tarano SpA", "IT", "Brescia"),
    ("Anadolu Metal Sanayi A.S.", "TR", "Konya"),
    ("Monterrey Autopartes SA de CV", "MX", "Monterrey"),
    ("Cebu Optics Manufacturing Inc", "PH", "Cebu"),
    ("Meridian Optics Trading", "AE", "Dubai"),          # denied-party variant
    ("Puerto Sol Logistics S.A.", "PA", "Colon"),
]

US_CONSIGNEES = [
    ("Pacific Home Surfaces Inc", "Anaheim CA"),
    ("Eastline Apparel Group LLC", "Newark NJ"),
    ("Lakeshore Toy Distributors Inc", "Chicago IL"),
    ("Bluegrass Beverage Imports LLC", "Louisville KY"),
    ("Summit Peak Outdoor Co", "Denver CO"),
    ("Harbor Coffee Roasters Inc", "Oakland CA"),
    ("Tri-State Produce Partners LLC", "Elizabeth NJ"),
    ("Ironclad Industrial Supply Corp", "Houston TX"),
    ("Blue Ridge Sporting Arms Inc", "Roanoke VA"),
    ("Great Lakes Defense Supply LLC", "Erie PA"),
    ("Castellan Furniture Works Inc", "High Point NC"),
    ("Velo City Electronics LLC", "Austin TX"),
    ("Pacific Crest Imports LLC", "Long Beach CA"),      # shell cluster
    ("PC Imports Group LLC", "Long Beach CA"),           # shell cluster
    ("Crestline Trade Partners LLC", "Long Beach CA"),   # shell cluster
]

SHELL_ADDRESS = "4410 Harbor Blvd Ste 220, Long Beach CA 90805"
SHELL_AGENT = "Registered Agents of California Inc"
SHELL_PHONE = "+1-562-555-0144"


def _phone(country):
    return f"+{R.randint(1, 98)}-{R.randint(200, 999)}-555-{R.randint(1000, 9999)}" if country != "US" else \
        f"+1-{R.randint(201, 989)}-555-{R.randint(1000, 9999)}"


def build_registry():
    """Synthetic corporate registry (the agent's OpenCorporates equivalent)."""
    registry = {}
    for name, country, city in FOREIGN_SHIPPERS:
        inc = TODAY - timedelta(days=R.randint(400, 9000))
        registry[name] = dict(
            name=name, country=country,
            address=f"{R.randint(10, 990)} {city} Industrial Zone, {city}",
            phone=_phone(country),
            registered_agent=f"{city} Corporate Services",
            incorporated=inc.isoformat(),
            officers=[f"Officer {chr(65 + R.randint(0, 20))}. {city[:3]}"],
            est_annual_revenue_usd=R.randint(8, 400) * 100_000,
        )
    for name, city in US_CONSIGNEES:
        shell = name in {"Pacific Crest Imports LLC", "PC Imports Group LLC", "Crestline Trade Partners LLC"}
        inc = TODAY - timedelta(days=R.randint(30, 150) if shell else R.randint(700, 9000))
        registry[name] = dict(
            name=name, country="US",
            address=SHELL_ADDRESS if shell else f"{R.randint(100, 9900)} Commerce Dr, {city}",
            phone=SHELL_PHONE if shell else _phone("US"),
            registered_agent=SHELL_AGENT if shell else f"{city.split()[0]} Agents LLC",
            incorporated=inc.isoformat(),
            officers=["D. Okafor"] if shell else [f"Officer {chr(65 + R.randint(0, 20))}. {city[:3]}"],
            est_annual_revenue_usd=R.randint(1, 4) * 100_000 if shell else R.randint(20, 900) * 100_000,
        )
    # Young shipper with thin financials (agent size-sanity target)
    registry["Meridian Optics Trading"]["incorporated"] = (TODAY - timedelta(days=95)).isoformat()
    registry["Meridian Optics Trading"]["est_annual_revenue_usd"] = 120_000
    return registry


ADVERSE_MEDIA = [
    dict(title="Customs seizure at Callao tied to produce exporter",
         body="Peruvian authorities seized 240 kg of cocaine concealed in a coffee "
              "consignment linked to Andes Verde Export SAC, according to port officials.",
         outlet="Maritime Trade Wire", date="2026-02-11"),
    dict(title="Investigators map procurement web behind sanctioned broker",
         body="Filings show Vulcan Components S.A. and affiliated trading firms moved "
              "precision metal parts through Panama free zones despite sanctions.",
         outlet="Export Control Journal", date="2025-11-03"),
    dict(title="Long Beach import ring under review for duty evasion",
         body="Sources say a cluster of importers registered at a single Long Beach "
              "suite, including Pacific Crest Imports LLC, is under review for "
              "systematic undervaluation of apparel entries.",
         outlet="Trade Compliance Daily", date="2026-05-19"),
]

# Historical confirmed violations imported at startup (simulates prior TECS /
# legacy case history so the repeat-offender layer has something to work with).
PRIOR_ENFORCEMENT = [
    dict(entity="Pacific Crest Imports LLC", category="fraud", date="2026-01-15",
         note="Confirmed undervaluation, entry liquidated with penalties"),
    dict(entity="Pacific Crest Imports LLC", category="fraud", date="2025-10-02",
         note="Confirmed misclassification to lower duty rate"),
    dict(entity="Andes Verde Export SAC", category="drug", date="2026-02-11",
         note="Narcotics seizure at origin port, shipper implicated"),
    dict(entity="Anadolu Metal Sanayi A.S.", category="arms", date="2024-08-20",
         note="Unlicensed export of controlled machined components (TECS lookout)"),
]

CLEAN_PAIRS = [
    # shipper, consignee, hs
    ("Hangzhou Brightline Ceramics Co Ltd", "Pacific Home Surfaces Inc", "6907.21"),
    ("Saigon Garment Export JSC", "Eastline Apparel Group LLC", "6109.10"),
    ("Dhaka Knitwear Collective Ltd", "Eastline Apparel Group LLC", "6109.10"),
    ("Guangzhou Playtime Toys Mfg", "Lakeshore Toy Distributors Inc", "9503.00"),
    ("Cafetales del Eje S.A.S.", "Harbor Coffee Roasters Inc", "0901.11"),
    ("Bananera Costa Dorada S.A.", "Tri-State Produce Partners LLC", "0803.90"),
    ("Frutas del Istmo S.A.", "Tri-State Produce Partners LLC", "0803.90"),
    ("Stuttgart Praezision GmbH", "Ironclad Industrial Supply Corp", "8409.91"),
    ("Officine Meccaniche Tarano SpA", "Ironclad Industrial Supply Corp", "8479.89"),
    ("Qingdao Ironworks Fabrication Co", "Ironclad Industrial Supply Corp", "7326.90"),
    ("Hanoi Woodcraft Furniture Co", "Castellan Furniture Works Inc", "9401.61"),
    ("Shenzhen Novapack Plastics Ltd", "Lakeshore Toy Distributors Inc", "3926.90"),
    ("Monterrey Autopartes SA de CV", "Ironclad Industrial Supply Corp", "8409.91"),
    ("Cebu Optics Manufacturing Inc", "Blue Ridge Sporting Arms Inc", "9013.10"),
    ("Stuttgart Praezision GmbH", "Great Lakes Defense Supply LLC", "9305.20"),
]

REGISTRY = build_registry()
_seq = [0]


def _mk_shipment(shipper, consignee, hs_code, **over):
    _seq[0] += 1
    hs = HS[hs_code]
    weight = R.uniform(2500, 21000)
    volume = weight / hs["density"] * R.uniform(0.93, 1.07)
    value = weight * hs["usd_per_kg"] * R.uniform(0.85, 1.15)
    origin = REGISTRY[shipper]["country"]
    lanes = list(COMMON_LANES.get(origin, set()))
    transit = R.sample(lanes, k=min(len(lanes), R.choice([0, 0, 1, 1, 2])))
    filed = TODAY - timedelta(days=R.randint(1, 45))
    sh = dict(
        shipment_id=f"ENT-2026-{100000 + _seq[0]}",
        filed=filed.isoformat(),
        port_of_entry=R.choice(US_PORTS),
        shipper=dict(name=shipper, **{k: REGISTRY[shipper][k] for k in ("country", "address", "phone", "registered_agent")}),
        consignee=dict(name=consignee, **{k: REGISTRY[consignee][k] for k in ("country", "address", "phone", "registered_agent")}),
        hs_code=hs_code,
        description=" ".join(R.sample(sorted(hs["keywords"]), k=min(3, len(hs["keywords"])))).title(),
        origin=origin,
        transit=transit,
        declared_value_usd=round(value, 2),
        weight_kg=round(weight, 1),
        volume_m3=round(volume, 2),
        related_party=False,
        late_routing_change=False,
        end_use="general resale",
    )
    sh.update(over)
    return sh


def generate():
    shipments = []

    # ~118 clean baseline shipments
    for _ in range(118):
        shipments.append(_mk_shipment(*R.choice(CLEAN_PAIRS)))

    # Drug-pattern seeds: cover-load HS, hot origin, route anomaly, density off
    for shipper, consignee, hs_code in [
        ("Andes Verde Export SAC", "Harbor Coffee Roasters Inc", "0901.11"),
        ("Andes Verde Export SAC", "Harbor Coffee Roasters Inc", "0901.11"),
        ("Bananera Costa Dorada S.A.", "Tri-State Produce Partners LLC", "0803.90"),
        ("Bananera Costa Dorada S.A.", "Crestline Trade Partners LLC", "0803.90"),
        ("Frutas del Istmo S.A.", "Tri-State Produce Partners LLC", "0803.90"),
        ("Hangzhou Brightline Ceramics Co Ltd", "Pacific Home Surfaces Inc", "6907.21"),
        ("Cafetales del Eje S.A.S.", "Harbor Coffee Roasters Inc", "0901.11"),
    ]:
        hs = HS[hs_code]
        w = R.uniform(9000, 20000)
        vol_true = w / hs["density"]
        sh = _mk_shipment(
            shipper, consignee, hs_code,
            transit=R.choice([["DO", "BE"], ["VE", "NL"], ["PA", "DO"], ["BE"]]),
            late_routing_change=R.random() < 0.75,
            weight_kg=round(w, 1),
            volume_m3=round(vol_true * R.uniform(1.45, 1.9), 2),  # too light for volume: hidden voids
        )
        shipments.append(sh)

    # Arms-pattern seeds
    shipments.append(_mk_shipment(
        "Cebu Optics Manufacturing Inc", "Summit Peak Outdoor Co", "9013.10",
        end_use="hunting equipment", weight_kg=420.0, volume_m3=1.1,
        declared_value_usd=76000.0))
    shipments.append(_mk_shipment(
        "Meridian Optics Trading", "Summit Peak Outdoor Co", "9013.10",
        end_use="sporting goods", weight_kg=310.0, volume_m3=0.8,
        declared_value_usd=54000.0, transit=["SG"]))
    shipments.append(_mk_shipment(
        "Anadolu Metal Sanayi A.S.", "Velo City Electronics LLC", "7326.90",
        end_use="industrial tooling", description="Machined Steel Brackets",
        weight_kg=5200.0, volume_m3=2.0))
    shipments.append(_mk_shipment(
        "Anadolu Metal Sanayi A.S.", "Great Lakes Defense Supply LLC", "9305.20",
        weight_kg=980.0, volume_m3=0.52))

    # Fraud-pattern seeds: undervaluation, vague descriptions, relabel, related party
    for i in range(6):
        hs_code = R.choice(["6109.10", "9503.00", "3926.90"])
        hs = HS[hs_code]
        w = R.uniform(4000, 15000)
        consignee = R.choice(["Pacific Crest Imports LLC", "PC Imports Group LLC", "Crestline Trade Partners LLC"])
        sh = _mk_shipment(
            R.choice(["Saigon Garment Export JSC", "Shenzhen Novapack Plastics Ltd", "Guangzhou Playtime Toys Mfg"]),
            consignee, hs_code,
            weight_kg=round(w, 1),
            volume_m3=round(w / hs["density"] * R.uniform(0.95, 1.05), 2),
            declared_value_usd=float(R.choice([
                round(w * hs["usd_per_kg"] * R.uniform(0.35, 0.55)),      # deep undervalue
                R.randrange(20, 60) * 1000,                                # suspicious round number
            ])),
            description=R.choice(["Assorted Household Goods", "General Merchandise", "Mixed Consumer Items"]),
        )
        shipments.append(sh)
    # Just-under-threshold entries
    shipments.append(_mk_shipment(
        "Shenzhen Novapack Plastics Ltd", "PC Imports Group LLC", "3926.90",
        weight_kg=180.0, volume_m3=0.62, declared_value_usd=785.0,
        description="Plastic Household Articles"))
    shipments.append(_mk_shipment(
        "Guangzhou Playtime Toys Mfg", "Crestline Trade Partners LLC", "9503.00",
        weight_kg=520.0, volume_m3=3.3, declared_value_usd=2450.0))
    # Transshipment relabel: apparel "from" Malaysia routed through Vietnam (a
    # typical producer), classic origin-swap to dodge origin-specific tariffs.
    sh = _mk_shipment("Hanoi Woodcraft Furniture Co", "Eastline Apparel Group LLC", "6109.10",
                      description="Cotton Knitted Shirts")
    sh["origin"] = "MY"
    sh["transit"] = ["VN", "SG"]
    shipments.append(sh)
    # Related-party transfer pricing
    shipments.append(_mk_shipment(
        "Monterrey Autopartes SA de CV", "Ironclad Industrial Supply Corp", "8409.91",
        related_party=True,
        weight_kg=8000.0, volume_m3=5.4,
        declared_value_usd=round(8000 * HS["8409.91"]["usd_per_kg"] * 0.42, 2)))

    R.shuffle(shipments)
    return shipments


def main():
    shipments = generate()
    with open("data/shipments.json", "w") as f:
        json.dump(shipments, f, indent=1)
    with open("data/registry.json", "w") as f:
        json.dump(REGISTRY, f, indent=1)
    with open("data/adverse_media.json", "w") as f:
        json.dump(ADVERSE_MEDIA, f, indent=1)
    with open("data/prior_enforcement.json", "w") as f:
        json.dump(PRIOR_ENFORCEMENT, f, indent=1)
    print(f"generated {len(shipments)} shipments, {len(REGISTRY)} registry records")


if __name__ == "__main__":
    main()
