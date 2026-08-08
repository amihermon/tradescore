"""Batch refresh of the two live-capable reference tables (Tier 1).

Run this on a schedule (cron/daily), not as part of scoring. It writes
data/hts_duty_rates.json and data/denied_parties_live.json; refdata.py picks
both up automatically on next import if present. Safe to run with zero
config: the USITC HTS pull always works, the CSL pull is a no-op without
TRADE_GOV_API_KEY set.

    python3 refresh_reference_data.py
"""
import json
import os

from refdata import HS
from refdata_live import refresh_hts_duty_rates, refresh_denied_parties

if __name__ == "__main__":
    rates = refresh_hts_duty_rates(HS.keys())
    print(f"HTS duty rates: {len(rates)}/{len(HS)} codes resolved to an ad valorem "
          f"rate -> data/hts_duty_rates.json")
    missing = [c for c in HS if c not in rates]
    if missing:
        print(f"  no ad valorem rate found for: {', '.join(missing)} "
              f"(compound/specific duty or no match; duty-delta skips these)")

    api_key = os.environ.get("TRADE_GOV_API_KEY")
    if not api_key:
        print("CSL screening: TRADE_GOV_API_KEY not set, skipped "
              "(register at https://developer.trade.gov/ for a free key)")
    else:
        try:
            with open("data/registry.json") as f:
                names = list(json.load(f).keys())
        except FileNotFoundError:
            names = []
        hits = refresh_denied_parties(names, api_key)
        print(f"CSL screening: {len(hits)} hit(s) across {len(names)} known entities "
              f"-> data/denied_parties_live.json")
