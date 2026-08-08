"""Risk summary panel logic: deterministic rollup of Steps 4/5 outputs into
a Low/Medium/High rating with a plain-language explanation. Deliberately
rule-based (not a separate opaque AI score) so the "why" is always traceable
to specific flags a broker already sees in the detail view."""
from app.models.shipment import ADCVDFlag, PGAFlag, RiskRating, ShipmentEntry


def compute_risk(shipment: ShipmentEntry) -> tuple[RiskRating, str]:
    reasons = []
    high, medium = False, False

    for li in shipment.line_items:
        unacknowledged_adcvd = [f for f in li.adcvd_flags if not f.acknowledged]
        if unacknowledged_adcvd:
            high = True
            reasons.append(
                f"Line {li.line_number}: unacknowledged AD/CVD exposure flagged "
                f"({', '.join(f.case_number for f in unacknowledged_adcvd)})"
            )
        unacknowledged_pga = [f for f in li.pga_flags if not f.acknowledged]
        if unacknowledged_pga:
            medium = True
            reasons.append(
                f"Line {li.line_number}: unacknowledged PGA requirement(s) "
                f"({', '.join(f.agency for f in unacknowledged_pga)})"
            )
        low_confidence = [s for s in li.hts_suggestions if s.confidence < 0.6]
        if low_confidence and not li.approved:
            medium = True
            reasons.append(f"Line {li.line_number}: low-confidence HTS suggestions pending broker review")

    if not reasons:
        return RiskRating.LOW, "No unacknowledged PGA/AD-CVD flags and no low-confidence classifications outstanding."

    rating = RiskRating.HIGH if high else (RiskRating.MEDIUM if medium else RiskRating.LOW)
    explanation = "This shipment is rated risk because: " + "; ".join(reasons) + \
        ". This rating reflects open items pending broker review, not a finding of noncompliance."
    return rating, explanation
