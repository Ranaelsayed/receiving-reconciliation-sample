# PO / 3PL Receiving Reconciliation

Matches what was ordered against what the warehouse actually received, and turns
every difference into an exception with a reason code and a claim value.

Part of a small set of supply-chain and commercial operations tools. All data here is
synthetic: no company, supplier or customer names and no real figures.

## What it does

- **Aggregates every receipt per PO line**, so a line delivered in three shipments is judged once.
- **Separates usable from damaged units**: a damaged carton counts as received for the paperwork and as open for the claim.
- **Reason codes**: `matched`, `short`, `over`, `damaged`, `not_received`, `late`, each with the action it implies.
- **Claim value at cost** for anything short or damaged, so the warehouse conversation has a number attached.
- **Duplicate tracking numbers** across lines are flagged, which is the usual sign of a mis-scanned carton.

## Run it

```bash
python3 reconcile.py
python3 reconcile.py --po PO-1043
```

Python 3 standard library only.

## Sample output

```
PO        Ln  SKU        Ordered  Usable Damaged   Open Days late  Reason        Claim
--------------------------------------------------------------------------------------
PO-1041   1   SKU-3001       600     600       0      0         0  matched           0.00
PO-1041   2   SKU-3002       240     240       0      0         0  matched           0.00
PO-1042   2   SKU-3004       240     200       0     40        11  short           168.00
PO-1043   2   SKU-3006       120      96      24     24         0  damaged          72.00
```

## Files

| File | What it is |
| --- | --- |
| `reconcile.py` | the reconciliation |
| `po_lines.csv` | purchase order lines with expected dates |
| `receipts.csv` | warehouse receipts, one row per carton or tracking number |
| `reconciliation_report.csv` | generated exception report (generated) |

## Where it comes from

Built from the shipping and 3PL work I do in medical supplies distribution: tracking
inbound cartons, matching a PO against what actually landed, and getting to the cause
of a shortage or a damaged lot with the warehouse and the supplier.
