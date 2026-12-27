#!/usr/bin/env python3
"""Compare verified 2026 virtual data room & client portal pricing.

Covers Papermark (USD/EUR), DocSend (USD), Digify (USD), Notion (USD), and FuseBase (USD).
Uses Python standard library only.
"""
import argparse
import json
from pathlib import Path

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "pricing-2026-12.json"


def compute_cost(
    plan: dict,
    seats: int,
    billing: str,
    partner_offer: bool,
    use_eur: bool,
) -> dict:
    extra = max(0, seats - plan["included_seats"])
    model = plan["billing_model"]
    cur = "EUR" if (use_eur and plan["vendor"] == "Papermark") else plan["currency"]
    if use_eur and plan["vendor"] == "Papermark":
        base = plan["eur_monthly_base_per_month"] if billing == "monthly" else plan["eur_annual_base_per_month"]
        extra_rate = plan.get("eur_monthly_extra_seat_per_month") if billing == "monthly" else plan.get("eur_extra_seat_per_month")
    else:
        base = plan["monthly_base_per_month"] if billing == "monthly" else plan["annual_base_per_month"]
        extra_rate = plan.get("monthly_extra_seat_per_month") if billing == "monthly" else plan.get("extra_seat_per_month")

    if base is None:
        return {
            "vendor": plan["vendor"],
            "plan": plan["plan"],
            "currency": cur,
            "monthly": None,
            "term_total": None,
            "note": f"No verified {billing} rate in dataset",
        }

    note = ""
    if model == "per_seat":
        monthly = base * seats
    elif model == "flat_plus_extra_seat":
        if extra > 0 and extra_rate is None:
            return {
                "vendor": plan["vendor"],
                "plan": plan["plan"],
                "currency": cur,
                "monthly": None,
                "term_total": None,
                "note": f"Exceeds {plan['included_seats']}-seat tier (upgrade required)",
            }
        monthly = base + extra * (extra_rate or 0.0)
        if extra > 0:
            note = f"Base {plan['included_seats']} + {extra} extra seats"
    else:
        if seats > plan["included_seats"]:
            return {
                "vendor": plan["vendor"],
                "plan": plan["plan"],
                "currency": cur,
                "monthly": None,
                "term_total": None,
                "note": f"Capped at {plan['included_seats']} user(s) — verify extra-seat quote",
            }
        monthly = base

    months = 3.0 if billing == "monthly" else 12.0
    if partner_offer and plan["vendor"] == "Papermark" and monthly > 0:
        eff_months = (3.0 * 0.8) if billing == "monthly" else 11.4
        term_total = monthly * eff_months
        note = (note + "; " if note else "") + "20% off first 3 mo partner offer"
    else:
        term_total = monthly * months

    return {
        "vendor": plan["vendor"],
        "plan": plan["plan"],
        "currency": cur,
        "monthly": monthly,
        "term_total": term_total,
        "note": note,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Data room & portal pricing comparator (Dec 2026)")
    parser.add_argument("--seats", type=int, default=3, help="Internal team members (default: 3)")
    parser.add_argument("--billing", choices=["annual", "monthly"], default="annual", help="Billing cycle")
    parser.add_argument("--need-nda", action="store_true", help="Filter to plans with NDA gating")
    parser.add_argument("--need-watermark", action="store_true", help="Filter to plans with dynamic watermarks")
    parser.add_argument("--need-portals", action="store_true", help="Filter to ongoing client portal plans")
    parser.add_argument("--need-analytics", action="store_true", help="Filter to page-by-page viewer analytics")
    parser.add_argument("--partner-offer", action="store_true", help="Apply Papermark 20%% off first 3 months")
    parser.add_argument("--papermark-eur", action="store_true", help="Display Papermark in EUR instead of USD")
    parser.add_argument("--include-free", action="store_true", help="Include $0 free plan")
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
        rows.append(compute_cost(plan, args.seats, args.billing, args.partner_offer, args.papermark_eur))

    rows.sort(key=lambda r: (r["term_total"] is None, r["currency"], r["term_total"] if r["term_total"] is not None else 0.0))
    term_label = "3-mo total" if args.billing == "monthly" else "Year 1"
    print(f"Verified dataset: {dataset['verified_date']} | Seats: {args.seats} | Billing: {args.billing}")
    print(f"{'Vendor':<11} {'Plan':<20} {'Cur':<4} {'Per mo':>9} {term_label:>11}  Notes")
    print("-" * 88)
    for r in rows:
        if r["term_total"] is None:
            print(f"{r['vendor']:<11} {r['plan']:<20} {r['currency']:<4} {'N/A':>9} {'N/A':>11}  {r['note']}")
        else:
            sym = "€" if r["currency"] == "EUR" else "$"
            print(
                f"{r['vendor']:<11} {r['plan']:<20} {r['currency']:<4} "
                f"{sym}{r['monthly']:>8.2f} {sym}{r['term_total']:>10.2f}  {r['note']}"
            )


if __name__ == "__main__":
    main()
