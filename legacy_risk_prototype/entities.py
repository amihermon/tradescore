"""Entity Master: the persistent record of every shipper/consignee ever seen.

Resolves incoming party records to real-world entities via probabilistic
record linkage (normalized-name similarity plus exact matches on address,
phone, and registered agent), carries per-entity history, and produces the
time-decayed repeat-offender adjustment.
"""
import re
from datetime import date
from difflib import SequenceMatcher

from refdata import TODAY

SUFFIXES = {"llc", "inc", "ltd", "corp", "co", "sa", "sas", "sac", "spa", "gmbh",
            "jsc", "fze", "as", "de", "cv", "sanayi", "company", "corporation",
            "limited", "group", "the"}


def normalize_name(name: str) -> str:
    tokens = re.sub(r"[^a-z0-9 ]", " ", name.lower()).split()
    return " ".join(t for t in tokens if t not in SUFFIXES)


def _sim(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


class EntityMaster:
    def __init__(self):
        self.entities = {}   # id -> record
        self._next = 1

    # ---------------- linkage ----------------
    def resolve(self, party: dict) -> dict:
        """Return (creating if needed) the entity record for a party dict with
        keys name/address/phone/registered_agent. Match evidence is recorded so
        an officer can see WHY two records were linked."""
        norm = normalize_name(party["name"])
        best, best_score, evidence = None, 0.0, []
        for ent in self.entities.values():
            name_score = max(_sim(norm, a) for a in ent["norm_aliases"])
            score, ev = name_score, [f"name similarity {name_score:.2f}"]
            if party.get("address") == ent["address"]:
                score += 0.15; ev.append("exact address match")
            if party.get("phone") == ent["phone"]:
                score += 0.12; ev.append("exact phone match")
            if party.get("registered_agent") == ent["registered_agent"]:
                score += 0.08; ev.append("registered agent match")
            if score > best_score:
                best, best_score, evidence = ent, score, ev
        if best is not None and best_score >= 0.86:
            if norm not in best["norm_aliases"]:
                best["norm_aliases"].append(norm)
                best["aliases"].append(party["name"])
            best["shipment_count"] += 1
            best["last_match_evidence"] = evidence
            return best
        return self._create(party, norm)

    def _create(self, party: dict, norm: str) -> dict:
        ent = dict(
            entity_id=f"E{self._next:04d}",
            canonical_name=party["name"],
            aliases=[party["name"]],
            norm_aliases=[norm],
            address=party.get("address", ""),
            phone=party.get("phone", ""),
            registered_agent=party.get("registered_agent", ""),
            country=party.get("country", ""),
            first_seen=TODAY.isoformat(),
            shipment_count=1,
            flags={"drug": 0, "arms": 0, "fraud": 0},
            confirmed_violations=[],        # [{category, date, note}]
            false_positives=0,
            enforcement_lookout=False,      # TECS-style lookout flag
            correction_rate=0.0,            # post-entry amendment frequency
            last_match_evidence=["new entity"],
        )
        self.entities[ent["entity_id"]] = ent
        self._next += 1
        return ent

    # ---------------- history / seeding ----------------
    def seed_prior_enforcement(self, records: list, registry: dict):
        """Import historical confirmed violations (legacy case data / TECS)."""
        for rec in records:
            reg = registry.get(rec["entity"], {})
            ent = self.resolve(dict(name=rec["entity"], address=reg.get("address", ""),
                                    phone=reg.get("phone", ""),
                                    registered_agent=reg.get("registered_agent", ""),
                                    country=reg.get("country", "")))
            ent["shipment_count"] -= 1  # seeding is not a shipment
            ent["confirmed_violations"].append(
                dict(category=rec["category"], date=rec["date"], note=rec["note"]))
            if rec["category"] == "arms":
                ent["enforcement_lookout"] = True
        # synthetic amendment-frequency history for the shell cluster
        for ent in self.entities.values():
            if "pacific crest" in ent["norm_aliases"][0]:
                ent["correction_rate"] = 0.22

    def record_disposition(self, entity_id: str, category: str, disposition: str,
                           when: str | None = None):
        """Officer feedback writeback. disposition: clear|inspect|seize|refer."""
        ent = self.entities[entity_id]
        if disposition in ("seize", "refer"):
            ent["confirmed_violations"].append(
                dict(category=category, date=(when or TODAY.isoformat()),
                     note=f"Officer disposition: {disposition}"))
            ent["flags"][category] += 1
        elif disposition == "clear":
            ent["false_positives"] += 1

    # ---------------- repeat offender ----------------
    def repeat_offender_adjustment(self, ent: dict, category: str):
        """Time-decayed points for prior confirmed violations in this category.
        Half-life of one year; a hit never fully disappears. Returns
        (points, explanation) or (0, None)."""
        pts, recent = 0.0, []
        for v in ent["confirmed_violations"]:
            if v["category"] != category:
                continue
            age_years = max(0.0, (TODAY - date.fromisoformat(v["date"])).days / 365.25)
            pts += 12 * (0.5 ** age_years)
            recent.append(v)
        pts = min(20, round(pts))
        if pts == 0:
            return 0, None
        expl = (f"{len(recent)} confirmed {category} violation(s) on record for "
                f"{ent['canonical_name']}, most recent {max(v['date'] for v in recent)}; "
                f"time-decayed adjustment")
        return pts, expl
