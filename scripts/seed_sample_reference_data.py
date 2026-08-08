"""Seeds a small number of illustrative AD/CVD orders, CROSS rulings, and
PGA triggers so the classification pipeline and dashboard have something to
retrieve against in development. THIS IS SAMPLE DATA, NOT A PRODUCTION
FEED — see README.md 'Data grounding: from sample to production' for what's
required before this goes live with real filings. Run scripts/ingest_hts.py
separately for real HTS data (that one is live/USITC-backed, not sample).

    python3 scripts/seed_sample_reference_data.py
"""
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.ai.rag.embeddings import embed_texts
from app.db import SessionLocal
from app.models.reference import ADCVDOrder, CROSSRuling, PGATrigger

SAMPLE_ADCVD_ORDERS = [
    dict(
        case_number="A-570-984", order_title="Certain Steel Nails from China", country="CN",
        scope_text=(
            "The merchandise covered by this order is certain steel nails having a "
            "shaft length up to 12 inches. Certain steel nails include, but are not "
            "limited to, nails made of round wire and nails that are cut from steel "
            "plate, whether smooth, barbed, or threaded."
        ),
        exclusions_text="Excludes nails specifically designed for use in the manufacture of furniture with a head diameter of 0.35 inches or less.",
        hts_codes_referenced="7317.00.55, 7317.00.65, 7317.00.75",
        federal_register_citation="73 FR 33977 (June 16, 2008)",
    ),
    dict(
        case_number="C-570-985", order_title="Certain Steel Nails from China (CVD)", country="CN",
        scope_text=(
            "Countervailing duty order covering the same scope as A-570-984: certain "
            "steel nails, whether or not galvanized or painted, in lengths up to 12 inches."
        ),
        exclusions_text=None,
        hts_codes_referenced="7317.00.55, 7317.00.65, 7317.00.75",
        federal_register_citation="73 FR 33977 (June 16, 2008)",
    ),
    dict(
        case_number="A-570-053", order_title="Certain Aluminum Extrusions from China", country="CN",
        scope_text=(
            "Aluminum extrusions are shapes and forms produced by an extrusion process "
            "made from aluminum alloys having metallic elements corresponding to the "
            "alloy series 1xxx through 8xxx. Aluminum extrusions may be finished "
            "(coated, painted, anodized) or unfinished, and may be fabricated or not."
        ),
        exclusions_text="Excludes finished heat sinks that meet specified thermal performance thresholds.",
        hts_codes_referenced="7604.21.0010, 7604.29.1010, 7608.20.0030",
        federal_register_citation="76 FR 30650 (May 26, 2011)",
    ),
]

SAMPLE_CROSS_RULINGS = [
    dict(
        ruling_number="NY N312345", ruling_date=datetime(2021, 7, 12, tzinfo=timezone.utc),
        hts_code="6109.10.0012", product_description="Men's cotton knit crew-neck T-shirt",
        ruling_text=(
            "The applicable subheading for the men's T-shirt will be 6109.10.0012, "
            "Harmonized Tariff Schedule of the United States (HTSUS), which provides "
            "for T-shirts, singlets, tank tops and similar garments, knitted or "
            "crocheted: of cotton: men's or boys': other: men's. The general rate of "
            "duty is 16.5% ad valorem."
        ),
    ),
    dict(
        ruling_number="NY N298877", ruling_date=datetime(2019, 3, 4, tzinfo=timezone.utc),
        hts_code="8517.13.0000", product_description="Smartphone with touch screen, cellular and Wi-Fi connectivity",
        ruling_text=(
            "The applicable subheading for the smartphone will be 8517.13.0000, HTSUS, "
            "which provides for telephones for cellular networks or for other wireless "
            "networks: smartphones. The rate of duty will be free."
        ),
    ),
    dict(
        ruling_number="NY N305512", ruling_date=datetime(2020, 8, 21, tzinfo=timezone.utc),
        hts_code="7317.00.5503", product_description="Steel wire nails, coil collated, 2.5 inch shank length",
        ruling_text=(
            "The applicable subheading for the collated steel wire nails is "
            "7317.00.5503, HTSUS. Note that nails of this description originating in "
            "China may be subject to antidumping/countervailing duty orders A-570-984 "
            "and C-570-985; importers should confirm current scope rulings with Commerce."
        ),
    ),
]

SAMPLE_PGA_TRIGGERS = [
    dict(
        agency="FDA", keyword_pattern=r"\b(cosmetic|lotion|lipstick|skincare|makeup)\b", hts_prefix="33",
        requirement="FDA cosmetics facility registration + product listing (MoCRA)",
        requirement_detail=(
            "Under the Modernization of Cosmetics Regulation Act (MoCRA), facilities "
            "that manufacture or process cosmetics for the U.S. market must register "
            "with FDA and each cosmetic product must be listed. Import entries for "
            "cosmetic products should carry FDA product code and facility registration "
            "number for CBP's PGA Message Set (FDA line)."
        ),
        source_url="https://www.fda.gov/cosmetics/cosmetics-laws-regulations/modernization-cosmetics-regulation-act-2022-mocra",
    ),
    dict(
        agency="FDA", keyword_pattern=r"\b(food|beverage|snack|supplement)\b", hts_prefix=None,
        requirement="FDA Prior Notice of Imported Food",
        requirement_detail=(
            "FDA requires prior notice before food (including dietary supplements and "
            "beverages) arrives in the U.S. Entries must include facility registration "
            "and prior notice confirmation number in the FDA PGA line."
        ),
        source_url="https://www.fda.gov/food/importing-food-products-united-states/prior-notice-imported-food",
    ),
    dict(
        agency="USDA_APHIS", keyword_pattern=r"\b(wood|lumber|plant|seed|fruit|vegetable)\b", hts_prefix=None,
        requirement="USDA APHIS phytosanitary / Lacey Act declaration",
        requirement_detail=(
            "Plant and plant-product imports may require a phytosanitary certificate "
            "and, for wood/wood products, a Lacey Act declaration (APHIS Core "
            "message set) identifying species and country of harvest."
        ),
        source_url="https://www.aphis.usda.gov/aphis/ourfocus/planthealth/import-information",
    ),
    dict(
        agency="CPSC", keyword_pattern=r"\b(toy|children|child|infant|crib)\b", hts_prefix=None,
        requirement="CPSC Certificate of Compliance (CPC) for children's products",
        requirement_detail=(
            "Consumer products subject to a CPSC-administered safety rule (notably "
            "children's products) require a Certificate of Compliance based on "
            "testing by a CPSC-accepted lab; importers must be able to furnish the "
            "CPC to CBP on request."
        ),
        source_url="https://www.cpsc.gov/Business--Manufacturing/Testing-Certification",
    ),
    dict(
        agency="EPA", keyword_pattern=r"\b(pesticide|engine|generator|motor|refrigerant)\b", hts_prefix=None,
        requirement="EPA Notice of Arrival (engines) / TSCA or FIFRA certification",
        requirement_detail=(
            "Nonroad/highway engines require an EPA Engine Declaration Form 3520-21; "
            "chemicals may require a TSCA positive/negative certification; pesticides "
            "require FIFRA-related documentation and EPA notice of arrival."
        ),
        source_url="https://www.epa.gov/importing-vehicles-and-engines",
    ),
]


def main():
    db = SessionLocal()
    try:
        # Batch all embeddings into one API call (not one per row) — this is
        # a handful of rows, but calling embed_text() in a loop fires one
        # request per row and can blow through a low-tier rate limit even
        # for a small dataset like this one.
        adcvd_texts = [f"{o['order_title']} ({o['case_number']}): {o['scope_text']}" for o in SAMPLE_ADCVD_ORDERS]
        cross_texts = [f"{r['product_description']}: {r['ruling_text']}" for r in SAMPLE_CROSS_RULINGS]
        all_embeddings = embed_texts(adcvd_texts + cross_texts)
        adcvd_embeddings = all_embeddings[:len(adcvd_texts)]
        cross_embeddings = all_embeddings[len(adcvd_texts):]

        for order, embedding in zip(SAMPLE_ADCVD_ORDERS, adcvd_embeddings):
            db.add(ADCVDOrder(**order, embedding=embedding))

        for ruling, embedding in zip(SAMPLE_CROSS_RULINGS, cross_embeddings):
            db.add(CROSSRuling(**ruling, embedding=embedding))

        for trigger in SAMPLE_PGA_TRIGGERS:
            db.add(PGATrigger(**trigger))

        db.commit()
        print(f"seeded {len(SAMPLE_ADCVD_ORDERS)} AD/CVD orders, "
              f"{len(SAMPLE_CROSS_RULINGS)} CROSS rulings, "
              f"{len(SAMPLE_PGA_TRIGGERS)} PGA triggers (all SAMPLE data)")
    finally:
        db.close()


if __name__ == "__main__":
    main()
