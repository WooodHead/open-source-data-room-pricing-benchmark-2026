#!/usr/bin/env python3
"""Compare verified December 2026 data room & client portal pricing.

Covers Papermark (EUR), Notion (USD), and FuseBase (USD).
DocSend is excluded because its pricing page sits behind bot verification.
Uses Python standard library only.
"""
import argparse
import json
from pathlib import Path

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "pricing-2026-12.json"


def compute_cost(plan: dict, seats: int, partner_offer: bool, eur_to_usd: float | None) -> dict:
    extra = max(0, seats - plan["included_seats"])
    model = plan["billing_model"]
    cur = plan["currency"]
    note = ""
    if model == "per_seat":
        monthly = plan["annual_base_per_month"] * seats
    elif model == "flat_plus_extra_seat":
        if extra > 0 and plan["extra_seat_per_month"] is None:
            return {
                "vendor": plan["vendor"],
                "plan": plan["plan"],
                "currency": cur,
                "monthly": None,
                "year1": None,
                "note": f"Exceeds {plan['included_seats']}-seat tier (upgrade required)",
            }
        monthly = plan["annual_base_per_month"] + extra * (plan["extra_seat_per_month"] or 0.0)
        if extra > 0:
            note = f"Base {plan['included_seats']} + {extra} extra seats"
    else:
        if seats > plan["included_seats"]:
            return {
                "vendor": plan["vendor"],
                "plan": plan["plan"],
                "currency": cur,
                "monthly": None,
                "year1": None,
                "note": f"Capped at {plan['included_seats']} internal member(s)",
            }
        monthly = plan["annual_base_per_month"]

    if partner_offer and plan["vendor"] == "Papermark" and monthly > 0:
        # 20% off first 3 months -> 3 * 0.8 + 9 = 11.4 equivalent months
        year1 = monthly * 11.4
        note = (note + "; " if note else "") + "20% off first 3 mo partner offer"
    else:
        year1 = monthly * 12.0

    if cur == "EUR" and eur_to_usd is not None:
        monthly *= eur_to_usd
        year1 *= eur_to_usd
        cur = "USD*"
        note = (note + "; " if note else "") + f"FX {eur_to_usd:.3f} USD/EUR"

    return {
        "vendor": plan["vendor"],
        "plan": plan["plan"],
        "currency": cur,
        "monthly": monthly,
        "year1": year1,
        "note": note,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Data room & portal pricing comparator (Dec 2026)")
    parser.add_argument("--seats", type=int, default=5, help="Internal team members (default: 5)")
    parser.add_argument("--need-nda", action="store_true", help="Filter to plans with NDA gating")
    parser.add_argument("--need-watermark", action="store_true", help="Filter to plans with dynamic watermarks")
    parser.add_argument("--need-portals", action="store_true", help="Filter to ongoing client portal plans")
    parser.add_argument("--need-analytics", action="store_true", help="Filter to page-by-page viewer analytics")
    parser.add_argument("--partner-offer", action="store_true", help="Apply Papermark 20%% off first 3 months")
    parser.add_argument("--eur-to-usd", type=float, default=None, help="Optional EUR->USD rate for side-by-side totals")
    parser.add_argument("--include-free", action="store_true", help="Include €0 free plan")
    args = parser.parse_args()

    if args.seats < 1:
        raise SystemExit("--seats must be >= 1")

    dataset = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    rows = []
    for plan in dataset["plans"]:
        if not args.include_free and plan["annual_base_per_month"] == 0.0:
            continue
        if args.need_nda and not plan["nda_gating"]:
            continue
        if args.need_watermark and not plan["dynamic_watermark"]:
            continue
        if args.need_portals and not plan["client_portals"]:
            continue
        if args.need_analytics and not plan["page_analytics"]:
            continue
        rows.append(compute_cost(plan, args.seats, args.partner_offer, args.eur_to_usd))

    rows.sort(key=lambda r: (r["year1"] is None, r["currency"], r["year1"] if r["year1"] is not None else 0.0))

    print(f"Verified dataset: {dataset['verified_date']} | Internal seats: {args.seats}")
    print(f"{'Vendor':<12} {'Plan':<12} {'Cur':<5} {'$/mo':>9} {'Year 1':>11}  Notes")
    print("-" * 82)
    for r in rows:
        if r["year1"] is None:
            print(f"{r['vendor']:<12} {r['plan']:<12} {r['currency']:<5} {'N/A':>9} {'N/A':>11}  {r['note']}")
        else:
            sym = "€" if r["currency"] == "EUR" else "$"
            print(
                f"{r['vendor']:<12} {r['plan']:<12} {r['currency']:<5} "
                f"{sym}{r['monthly']:>8.2f} {sym}{r['year1']:>10.2f}  {r['note']}"
            )


if __name__ == "__main__":
    main()
