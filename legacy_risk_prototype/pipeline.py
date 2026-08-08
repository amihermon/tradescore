"""Pipeline orchestration.

ingest -> entity resolution -> initial scoring (revision 1) -> selective agent
enrichment -> re-score (revision 2) -> threshold flags -> results.

Scores are immutable revisions: new information never overwrites a score, it
appends a new revision with a reason, so every number an officer sees can be
traced to what the system knew at the time and which engine version produced it.
"""
import json

from entities import EntityMaster
from scoring import (score_drug, score_arms, score_fraud, composite,
                     _route_anomaly)
from agent import should_trigger, run_research

ENGINE_VERSION = "score-engine 0.1.0 / agent 0.1.0"


class Pipeline:
    def __init__(self, shipments, registry, adverse_media, prior_enforcement):
        self.shipments = sorted(shipments, key=lambda s: s["filed"])
        self.registry = registry
        self.adverse_media = adverse_media
        self.em = EntityMaster()
        self.em.seed_prior_enforcement(prior_enforcement, registry)
        self.dossiers = {}          # entity_id -> dossier (cached, run once)
        self.results = []
        self.feedback_log = []

    # ------------------------------------------------------------ run
    def run(self):
        for sh in self.shipments:
            self.results.append(self._process(sh))
        return self.results

    def _score_all(self, sh, es, ec, agent_signal):
        d = score_drug(sh, es, ec, self.registry, self.em)
        a = score_arms(sh, es, ec, self.registry, self.em)
        f = score_fraud(sh, es, ec, self.registry, self.em, agent_signal)
        return d, a, f

    def _process(self, sh):
        es = self.em.resolve(sh["shipper"])
        ec = self.em.resolve(sh["consignee"])

        # revision 1: what the system knows at filing time
        d1, a1, f1 = self._score_all(sh, es, ec, agent_signal=None)
        revisions = [dict(rev=1, reason="Initial scoring on entry/ISF filing",
                          engine=ENGINE_VERSION,
                          scores=dict(drug=d1["total"], arms=a1["total"], fraud=f1["total"]))]
        drug, arms, fraud = d1, a1, f1

        # selective agent enrichment
        route_pts, _ = _route_anomaly(sh)
        flagged = [e for e in self.em.entities.values()
                   if e["confirmed_violations"] or e["enforcement_lookout"]]
        attached, best_signal = [], None
        for ent in (es, ec):
            reasons = should_trigger(ent, self.registry, route_pts, flagged)
            if not reasons:
                continue
            if ent["entity_id"] not in self.dossiers:
                self.dossiers[ent["entity_id"]] = run_research(
                    ent, self.registry, self.adverse_media, self.em,
                    sh["declared_value_usd"], reasons)
            dossier = self.dossiers[ent["entity_id"]]
            attached.append(ent["entity_id"])
            if best_signal is None or dossier["signal"]["points"] > best_signal["points"]:
                best_signal = dossier["signal"]

        # revision 2: dossier evidence factored in (fraud + behavioral inputs)
        if attached and best_signal and best_signal["points"] > 0:
            drug, arms, fraud = self._score_all(sh, es, ec, best_signal)
            revisions.append(dict(
                rev=2, engine=ENGINE_VERSION,
                reason=f"Agent dossier attached for {', '.join(attached)}; "
                       f"research signal factored into fraud score",
                scores=dict(drug=drug["total"], arms=arms["total"], fraud=fraud["total"])))

        comp_view = composite(drug, arms, fraud)
        return dict(
            shipment=sh,
            shipper_entity=es["entity_id"], consignee_entity=ec["entity_id"],
            scores=dict(drug=drug, arms=arms, fraud=fraud),
            composite=comp_view,
            flagged=comp_view["flagged"],
            flag_reasons=[c for c, s in (("drug", drug), ("arms", arms), ("fraud", fraud))
                          if s["flagged"]] + (["composite"] if comp_view["avg"] >=
                                              comp_view["composite_threshold"] else []),
            dossiers=attached,
            revisions=revisions,
        )

    # ------------------------------------------------------------ feedback
    def record_disposition(self, shipment_id, disposition, category):
        """Officer disposition writeback: clear | inspect | seize | refer.
        Updates the Entity Master for both parties and the feedback log that
        the next retraining cycle consumes."""
        res = next(r for r in self.results if r["shipment"]["shipment_id"] == shipment_id)
        for eid in (res["shipper_entity"], res["consignee_entity"]):
            self.em.record_disposition(eid, category, disposition)
        entry = dict(shipment_id=shipment_id, disposition=disposition,
                     category=category,
                     truth="true_positive" if disposition in ("seize", "refer")
                     else "false_positive" if disposition == "clear" else "pending")
        self.feedback_log.append(entry)
        return entry


def load_and_run(data_dir="data"):
    def _load(name):
        with open(f"{data_dir}/{name}.json") as f:
            return json.load(f)
    p = Pipeline(_load("shipments"), _load("registry"),
                 _load("adverse_media"), _load("prior_enforcement"))
    p.run()
    return p
