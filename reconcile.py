#!/usr/bin/env python3
"""PO vs. 3PL receiving reconciliation.

Matches what was ordered against what the warehouse actually received, and turns
the difference into an exception list with a reason code and a claim value: short
shipments, damaged units, over-shipments, lines nobody received, and receipts that
arrived after the expected date.

Usage:
    python3 reconcile.py
    python3 reconcile.py --po PO-1043
"""
from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from datetime import date

REASON_CODES = {
    "matched": "received in full",
    "short": "fewer units than ordered, claim the supplier",
    "over": "more units than ordered, confirm before paying",
    "damaged": "units received but not sellable, claim or return",
    "not_received": "no receipt recorded, chase the warehouse",
    "late": "received after the expected date",
}


def parse_date(value):
    year, month, day = (int(part) for part in value.split("-"))
    return date(year, month, day)


def load_po_lines(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return [
            {
                "po_number": row["po_number"],
                "line": int(row["line"]),
                "sku": row["sku"],
                "description": row["description"],
                "qty_ordered": float(row["qty_ordered"]),
                "unit_cost": float(row["unit_cost"]),
                "po_date": parse_date(row["po_date"]),
                "expected_date": parse_date(row["expected_date"]),
            }
            for row in csv.DictReader(fh)
        ]


def load_receipts(path):
    receipts = defaultdict(list)
    tracking_seen = defaultdict(set)
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            key = (row["po_number"], int(row["line"]))
            receipts[key].append(
                {
                    "tracking_number": row["tracking_number"],
                    "received_date": parse_date(row["received_date"]),
                    "qty_received": float(row["qty_received"]),
                    "condition": row["condition"],
                }
            )
            tracking_seen[row["tracking_number"]].add(key)
    duplicates = {t: keys for t, keys in tracking_seen.items() if len(keys) > 1}
    return receipts, duplicates


def reconcile(po_lines, receipts):
    rows = []
    for line in po_lines:
        key = (line["po_number"], line["line"])
        entries = receipts.get(key, [])
        usable = sum(e["qty_received"] for e in entries if e["condition"] == "ok")
        damaged = sum(e["qty_received"] for e in entries if e["condition"] != "ok")
        received_total = usable + damaged
        last_receipt = max((e["received_date"] for e in entries), default=None)

        if not entries:
            reason = "not_received"
        elif received_total < line["qty_ordered"]:
            reason = "short"
        elif received_total > line["qty_ordered"]:
            reason = "over"
        elif damaged:
            reason = "damaged"
        elif last_receipt and last_receipt > line["expected_date"]:
            reason = "late"
        else:
            reason = "matched"

        gap = line["qty_ordered"] - usable
        claim_value = max(0.0, gap) * line["unit_cost"] if reason != "over" else 0.0
        rows.append(
            {
                "po_number": line["po_number"],
                "line": line["line"],
                "sku": line["sku"],
                "description": line["description"],
                "qty_ordered": line["qty_ordered"],
                "qty_usable": usable,
                "qty_damaged": damaged,
                "open_qty": max(0.0, line["qty_ordered"] - usable),
                "expected_date": line["expected_date"].isoformat(),
                "last_receipt": last_receipt.isoformat() if last_receipt else "",
                "days_late": max(0, (last_receipt - line["expected_date"]).days) if last_receipt else "",
                "reason": reason,
                "claim_value": claim_value,
            }
        )
    return rows


def report(rows, duplicates):
    header = (
        f"{'PO':<10}{'Ln':<4}{'SKU':<10}{'Ordered':>8}{'Usable':>8}{'Damaged':>8}"
        f"{'Open':>7}{'Days late':>10}  {'Reason':<14}Claim"
    )
    print(header)
    print("-" * len(header))
    for row in rows:
        late = row["days_late"] if row["days_late"] != "" else "-"
        print(
            f"{row['po_number']:<10}{row['line']:<4}{row['sku']:<10}{row['qty_ordered']:>8.0f}"
            f"{row['qty_usable']:>8.0f}{row['qty_damaged']:>8.0f}{row['open_qty']:>7.0f}"
            f"{str(late):>10}  {row['reason']:<14}{row['claim_value']:>8.2f}"
        )

    exceptions = [r for r in rows if r["reason"] != "matched"]
    total_claim = sum(r["claim_value"] for r in rows)
    print(f"\n{len(rows)} lines reconciled, {len(exceptions)} exceptions, "
          f"claim value {total_claim:,.2f} at cost.")
    for row in exceptions:
        print(f"  {row['po_number']} line {row['line']} {row['sku']}: {REASON_CODES[row['reason']]}")
    if duplicates:
        print("\nDuplicate tracking numbers across lines:")
        for tracking, keys in duplicates.items():
            where = ", ".join(f"{po}/{line}" for po, line in sorted(keys))
            print(f"  {tracking}: {where}")
    print("\nReason codes: " + "; ".join(f"{k} = {v}" for k, v in REASON_CODES.items()))


def write_csv(rows, path):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        for row in rows:
            writer.writerow({k: (round(v, 2) if isinstance(v, float) else v) for k, v in row.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--po-lines", default="po_lines.csv")
    parser.add_argument("--receipts", default="receipts.csv")
    parser.add_argument("--po", help="only reconcile one PO number")
    parser.add_argument("--output", default="reconciliation_report.csv")
    args = parser.parse_args()

    po_lines = load_po_lines(args.po_lines)
    if args.po:
        po_lines = [line for line in po_lines if line["po_number"] == args.po]
    receipts, duplicates = load_receipts(args.receipts)
    rows = reconcile(po_lines, receipts)
    report(rows, duplicates)
    write_csv(rows, args.output)
    print(f"\nWritten to {args.output}")


if __name__ == "__main__":
    main()
