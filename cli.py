#!/usr/bin/env python3
"""Reconcile a cash ledger against a bank statement.

CSV schema for both files: date,amount,reference,description
(amount signed: + deposit/credit, - payment/charge)

Example:
    python cli.py --book ledger.csv --bank statement.csv \
        --book-balance 5000 --bank-balance 5200
"""
import argparse
import csv
import json
import sys

from bankrec import Entry, reconcile


def _load(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return [Entry.create(r["date"], float(r["amount"]),
                             r.get("reference", ""), r.get("description", ""))
                for r in csv.DictReader(fh)]


def _fmt(entries):
    return [{"date": str(e.date), "amount": e.amount, "reference": e.reference,
             "description": e.description} for e in entries]


def main(argv=None):
    p = argparse.ArgumentParser(description="Bank reconciliation.")
    p.add_argument("--book", required=True, help="ledger CSV")
    p.add_argument("--bank", required=True, help="bank statement CSV")
    p.add_argument("--book-balance", type=float, required=True)
    p.add_argument("--bank-balance", type=float, required=True)
    p.add_argument("--window", type=int, default=5, help="match date window (days)")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)

    try:
        book = _load(args.book)
        bank = _load(args.bank)
    except (OSError, KeyError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    rec = reconcile(book, bank, args.book_balance, args.bank_balance, args.window)

    if args.json:
        print(json.dumps({
            "matched": len(rec.matched),
            "deposits_in_transit": _fmt(rec.deposits_in_transit),
            "outstanding_checks": _fmt(rec.outstanding_checks),
            "bank_credits_unbooked": _fmt(rec.bank_credits_unbooked),
            "bank_charges_unbooked": _fmt(rec.bank_charges_unbooked),
            "adjusted_book": rec.adjusted_book,
            "adjusted_bank": rec.adjusted_bank,
            "difference": rec.difference,
            "reconciled": rec.reconciled,
        }, indent=2))
        return 0 if rec.reconciled else 1

    print(f"matched pairs:          {len(rec.matched)}")
    print(f"deposits in transit:    {len(rec.deposits_in_transit)} "
          f"({sum(e.amount for e in rec.deposits_in_transit):,.2f})")
    print(f"outstanding checks:     {len(rec.outstanding_checks)} "
          f"({sum(e.amount for e in rec.outstanding_checks):,.2f})")
    print(f"bank credits unbooked:  {len(rec.bank_credits_unbooked)} "
          f"({sum(e.amount for e in rec.bank_credits_unbooked):,.2f})")
    print(f"bank charges unbooked:  {len(rec.bank_charges_unbooked)} "
          f"({sum(e.amount for e in rec.bank_charges_unbooked):,.2f})")
    print(f"adjusted book balance:  {rec.adjusted_book:,.2f}")
    print(f"adjusted bank balance:  {rec.adjusted_bank:,.2f}")
    print(f"difference:             {rec.difference:,.2f}")
    print(f"RECONCILED: {rec.reconciled}")
    return 0 if rec.reconciled else 1


if __name__ == "__main__":
    raise SystemExit(main())
