"""Run the whole prototype:  python3 main.py
Generates data, runs the pipeline, demonstrates the feedback loop, writes
results.json and dashboard.html.
"""
import json

import datagen
import dashboard
from pipeline import load_and_run, ENGINE_VERSION


def main():
    datagen.main()
    p = load_and_run()

    flagged = [r for r in p.results if r["flagged"]]
    print(f"\nscored {len(p.results)} shipments — {len(flagged)} flagged, "
          f"{len(p.dossiers)} agent dossiers run "
          f"(selective triggering, not one per shipment)")

    by_cat = {"drug": 0, "arms": 0, "fraud": 0, "composite": 0}
    for r in flagged:
        for c in r["flag_reasons"]:
            by_cat[c] += 1
    print("flags by category:", by_cat)

    print("\ntop flags:")
    flagged.sort(key=lambda r: -max(r["scores"][k]["total"] for k in ("drug", "arms", "fraud")))
    for r in flagged[:8]:
        s = r["shipment"]
        sc = {k: r["scores"][k]["total"] for k in ("drug", "arms", "fraud")}
        print(f"  {s['shipment_id']}  {s['shipper']['name'][:34]:36}→ "
              f"{s['consignee']['name'][:30]:32} {sc}  [{','.join(r['flag_reasons'])}]"
              f"{'  +dossier' if r['dossiers'] else ''}")

    # ---- demonstrate the officer feedback loop on two flags
    print("\nfeedback loop demo:")
    demo = flagged[:2]
    for r in demo:
        cat = r["flag_reasons"][0] if r["flag_reasons"][0] != "composite" else "fraud"
        entry = p.record_disposition(r["shipment"]["shipment_id"], "seize", cat)
        ec = p.em.entities[r["consignee_entity"]]
        pts, _ = p.em.repeat_offender_adjustment(ec, cat)
        print(f"  {entry['shipment_id']}: officer disposition 'seize' ({cat}) -> "
              f"{ec['canonical_name']} now carries a +{pts} repeat-offender "
              f"adjustment on future {cat} scores")

    with open("data/results.json", "w") as f:
        json.dump(dict(engine=ENGINE_VERSION, results=p.results,
                       dossiers=p.dossiers, feedback=p.feedback_log), f, indent=1)
    out = dashboard.build(p.results, p.dossiers, ENGINE_VERSION)
    print(f"\nwrote data/results.json and {out}")


if __name__ == "__main__":
    main()
