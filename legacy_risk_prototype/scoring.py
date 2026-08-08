"""The three-category scoring engine.

Every criterion returns a component dict: criterion, points, max_points,
explanation (officer-readable, one line), source (which field/model/agent
produced it). Category total = capped sum of components. Nothing is hidden
inside a blended number; the breakdown IS the score.
"""
from datetime import date

from refdata import (HS, COUNTRY_DRUG_RISK, COMMON_LANES, DENIED_PARTIES,
                     LICENSED_IMPORTERS, DE_MINIMIS_USD, INFORMAL_ENTRY_USD, TODAY)
from entities import normalize_name

FLAG_THRESHOLD = 70
COMPOSITE_THRESHOLD = 55

_DENIED_NORM = {normalize_name(d["name"]): d for d in DENIED_PARTIES}
_LICENSED_NORM = {normalize_name(n) for n in LICENSED_IMPORTERS}
_BENIGN_END_USES = ("hunting", "sporting", "camping", "industrial tooling")


def comp(criterion, points, max_points, explanation, source):
    return dict(criterion=criterion, points=int(round(points)), max_points=max_points,
                explanation=explanation, source=source)


def _cap(components, cat):
    total = min(100, sum(c["points"] for c in components))
    return dict(category=cat, total=total, flagged=total >= FLAG_THRESHOLD,
                threshold=FLAG_THRESHOLD, components=components)


def _cv_stub(cat_hint):
    return comp("Computer vision signature", 0, 20,
                "Scanner imagery not available for this shipment (CV module stubbed "
                f"for MVP; would contribute {cat_hint} signal when imagery exists)",
                "cv-stub v0")


def _route_anomaly(sh):
    """Shared behavioral criterion (feeds drug and, at half weight, arms)."""
    lanes = COMMON_LANES.get(sh["origin"], set())
    odd = [t for t in sh["transit"] if t not in lanes]
    pts, bits = 0, []
    if odd:
        pts += min(10, 6 * len(odd))
        bits.append(f"transshipment via {', '.join(odd)} is off the normal "
                    f"{sh['origin']}→US lane pattern")
    if len(sh["transit"]) >= 3:
        pts += 3; bits.append("unusually many hops")
    if sh.get("late_routing_change"):
        pts += 5; bits.append("routing changed after initial filing")
    return min(15, pts), "; ".join(bits)


# ------------------------------------------------------------------ drug
def score_drug(sh, ent_shipper, ent_consignee, registry, em):
    hs = HS[sh["hs_code"]]
    c = []

    r = hs["drug_cover"]
    if r >= 0.3:
        c.append(comp("HS category cover-load risk", 20 * r, 20,
                      f"{hs['desc']} (HS {sh['hs_code']}) is a category with elevated "
                      f"historical use as a concealment cover load (weighting {r:.2f})",
                      "seizure statistics by HS category"))

    orisk = COUNTRY_DRUG_RISK.get(sh["origin"], 0.0)
    if orisk >= 0.3:
        c.append(comp("Origin country risk", 15 * orisk, 15,
                      f"Origin {sh['origin']} carries elevated seizure-statistics "
                      f"weighting ({orisk:.2f})", "DEA/CBP seizure statistics (synthetic)"))
    trisk = max((COUNTRY_DRUG_RISK.get(t, 0.0) for t in sh["transit"]), default=0.0)
    if trisk >= 0.4:
        c.append(comp("Transit country risk", 12 * trisk, 12,
                      f"Transshipment through {', '.join(sh['transit'])} includes a "
                      f"high-risk hub (weighting {trisk:.2f})",
                      "DEA/CBP seizure statistics (synthetic)"))

    pts, why = _route_anomaly(sh)
    if pts:
        c.append(comp("Route anomaly", pts, 15, why.capitalize(), "behavioral model"))

    dens_expected = hs["density"]
    dens_actual = sh["weight_kg"] / max(sh["volume_m3"], 0.01)
    dev = abs(dens_actual / dens_expected - 1)
    if dev > 0.25:
        c.append(comp("Density/weight mismatch", min(20, (dev - 0.25) * 45 + 10), 20,
                      f"Declared cargo works out to {dens_actual:.0f} kg/m³ vs "
                      f"~{dens_expected} kg/m³ typical for {hs['desc'].lower()} "
                      f"({dev:.0%} off); physical inconsistency consistent with voids "
                      f"or substituted contents", "manifest weight/volume fields"))

    c.append(_cv_stub("concealment"))

    for ent, role in ((ent_shipper, "shipper"), (ent_consignee, "consignee")):
        reg = registry.get(ent["canonical_name"])
        if reg is None:
            c.append(comp(f"Unverifiable {role}", 8, 8,
                          f"{ent['canonical_name']} has no corporate registry match",
                          "entity resolution"))
        elif (TODAY - date.fromisoformat(reg["incorporated"])).days < 183:
            c.append(comp(f"Newly formed {role}", 6, 8,
                          f"{ent['canonical_name']} incorporated "
                          f"{reg['incorporated']} (under 6 months ago)",
                          "corporate registry"))
        pts, expl = em.repeat_offender_adjustment(ent, "drug")
        if pts:
            c.append(comp(f"Repeat offender adjustment ({role})", pts, 20, expl,
                          "Entity Master"))
    return _cap(c, "drug")


# ------------------------------------------------------------------ arms
def score_arms(sh, ent_shipper, ent_consignee, registry, em):
    hs = HS[sh["hs_code"]]
    c = []

    r = hs["arms_risk"]
    if r >= 0.2:
        c.append(comp("HS code weapons/dual-use risk", 25 * r, 25,
                      f"{hs['desc']} (HS {sh['hs_code']}) is a weapons-related or "
                      f"dual-use category (weighting {r:.2f})",
                      "controlled-goods HS mapping"))

    licensed = normalize_name(sh["consignee"]["name"]) in _LICENSED_NORM
    if hs["requires_license"] and not licensed:
        c.append(comp("Consignee licensing gap", 25, 25,
                      f"HS {sh['hs_code']} normally requires an FFL/ATF import permit; "
                      f"no license on record for {sh['consignee']['name']}",
                      "FFL/ATF permit registry (synthetic)"))

    for party in (sh["shipper"], sh["consignee"]):
        hit = _DENIED_NORM.get(normalize_name(party["name"]))
        if hit:
            c.append(comp("Denied party match", 30, 30,
                          f"{party['name']} matches '{hit['name']}' on the "
                          f"{hit['list']}: {hit['reason']}",
                          "OFAC/BIS consolidated screening"))

    if r >= 0.4 and not licensed and any(b in sh["end_use"].lower() for b in _BENIGN_END_USES):
        c.append(comp("End-use documentation mismatch", 15, 15,
                      f"Declared end use '{sh['end_use']}' does not square with a "
                      f"controlled classification and an unlicensed consignee",
                      "entry declaration vs HS classification"))

    pts, why = _route_anomaly(sh)
    if pts and r >= 0.2:
        c.append(comp("Route anomaly", round(pts / 2), 8, why.capitalize(),
                      "behavioral model"))

    c.append(_cv_stub("metal density/shape"))

    for ent, role in ((ent_shipper, "shipper"), (ent_consignee, "consignee")):
        if ent["enforcement_lookout"]:
            c.append(comp(f"Enforcement lookout ({role})", 15, 15,
                          f"{ent['canonical_name']} carries an active law-enforcement "
                          f"lookout from a prior export-control action",
                          "TECS read integration (synthetic)"))
        pts, expl = em.repeat_offender_adjustment(ent, "arms")
        if pts:
            c.append(comp(f"Repeat offender adjustment ({role})", pts, 20, expl,
                          "Entity Master"))
    return _cap(c, "arms")


# ------------------------------------------------------------------ fraud
def score_fraud(sh, ent_shipper, ent_consignee, registry, em, agent_signal=None):
    hs = HS[sh["hs_code"]]
    c = []

    bench = hs["usd_per_kg"]
    unit = sh["declared_value_usd"] / max(sh["weight_kg"], 0.1)
    under = (bench - unit) / bench
    if under > 0.30:
        c.append(comp("Declared value below benchmark", min(25, (under - 0.30) * 50 + 8), 25,
                      f"Declared ${unit:.2f}/kg vs trailing benchmark ~${bench:.2f}/kg "
                      f"for HS {sh['hs_code']} from {sh['origin']} ({under:.0%} under)",
                      "valuation model vs market benchmark"))

    desc_tokens = set(normalize_name(sh["description"]).split())
    overlap = desc_tokens & hs["keywords"]
    if not overlap:
        c.append(comp("Description / HS code mismatch", 18, 20,
                      f"Free-text description '{sh['description']}' shares no terms "
                      f"with HS {sh['hs_code']} ({hs['desc']}); semantic distance high",
                      "NLP embedding comparison (token model in MVP)"))
    elif len(overlap) / max(1, len(desc_tokens)) < 0.34:
        c.append(comp("Description / HS code weak match", 8, 20,
                      f"Description '{sh['description']}' only loosely matches "
                      f"HS {sh['hs_code']} ({hs['desc']})",
                      "NLP embedding comparison (token model in MVP)"))

    if hs.get("duty_rate") is not None and under > 0.30:
        evaded = hs["duty_rate"] * (bench - unit) * sh["weight_kg"]
        if evaded >= 50:
            c.append(comp("Duty evasion exposure", min(20, 8 + evaded / 500), 20,
                          f"At the {hs['duty_rate']:.1%} MFN duty rate for HS "
                          f"{sh['hs_code']}, the valuation gap works out to "
                          f"~${evaded:,.0f} in duty this entry would avoid if the "
                          f"declared value understates the benchmark",
                          "USITC HTS duty rate x valuation model"))

    v = sh["declared_value_usd"]
    pts, bits = 0, []
    if v >= 5000 and v % 1000 == 0:
        pts += 6; bits.append(f"round-number declared value (${v:,.0f})")
    if DE_MINIMIS_USD * 0.9 <= v < DE_MINIMIS_USD:
        pts += 9; bits.append(f"value sits just under the ${DE_MINIMIS_USD} de minimis threshold")
    if INFORMAL_ENTRY_USD * 0.9 <= v < INFORMAL_ENTRY_USD:
        pts += 6; bits.append(f"value sits just under the ${INFORMAL_ENTRY_USD:,} informal entry threshold")
    if pts:
        c.append(comp("Under-invoicing pattern", min(15, pts), 15,
                      "; ".join(bits).capitalize(), "valuation pattern rules"))

    producers = hs["producers"]
    if sh["origin"] not in producers:
        relabel = [t for t in sh["transit"] if t in producers]
        if relabel:
            c.append(comp("Origin marking discrepancy", 15, 15,
                          f"Declared origin {sh['origin']} is not a typical producer of "
                          f"{hs['desc'].lower()}, but the routing passes through "
                          f"{', '.join(relabel)}, which is; pattern consistent with "
                          f"transshipment relabeling to dodge origin-specific tariffs",
                          "origin/production reference + routing"))
        else:
            c.append(comp("Unusual origin for category", 6, 15,
                          f"{sh['origin']} is not a typical producer of {hs['desc'].lower()}",
                          "origin/production reference"))

    if sh["related_party"] and abs(under) > 0.20:
        c.append(comp("Related-party transfer pricing anomaly", 15, 15,
                      f"Buyer and seller are related parties and the declared price "
                      f"deviates {under:.0%} from market; pricing looks structured to "
                      f"minimize duty rather than reflect market value",
                      "entry summary related-party flag + valuation model"))

    for ent, role in ((ent_shipper, "shipper"), (ent_consignee, "consignee")):
        if ent["correction_rate"] > 0.15:
            c.append(comp(f"Post-entry correction pattern ({role})",
                          min(10, ent["correction_rate"] * 40), 10,
                          f"{ent['canonical_name']} amends {ent['correction_rate']:.0%} "
                          f"of its entries after filing; persistent 'please revise' "
                          f"pattern", "ACE amendment history (synthetic)"))
        pts, expl = em.repeat_offender_adjustment(ent, "fraud")
        if pts:
            c.append(comp(f"Repeat offender adjustment ({role})", pts, 20, expl,
                          "Entity Master"))

    if agent_signal and agent_signal["points"] > 0:
        c.append(comp("AI agent research signal", agent_signal["points"], 12,
                      agent_signal["explanation"], "agent dossier (see attachment)"))
    return _cap(c, "fraud")


def composite(drug, arms, fraud):
    scores = dict(drug=drug["total"], arms=arms["total"], fraud=fraud["total"])
    avg = round(sum(scores.values()) / 3)
    flagged = any(s >= FLAG_THRESHOLD for s in scores.values()) or avg >= COMPOSITE_THRESHOLD
    return dict(max=max(scores.values()), avg=avg, flagged=flagged,
                composite_threshold=COMPOSITE_THRESHOLD)
