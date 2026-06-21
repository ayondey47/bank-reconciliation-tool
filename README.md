# bank-reconciliation-tool

![tests](https://github.com/ayondey47/bank-reconciliation-tool/actions/workflows/tests.yml/badge.svg)

Reconcile a cash **ledger** against a **bank statement**: match entries, classify
the leftovers, and compute adjusted balances the way an accountant would. Pure
Python standard library, no dependencies.

## Signed-amount convention

Deposits/credits are **positive**, payments/withdrawals and bank charges are
**negative**, in both the ledger and the bank statement.

## What it produces

Entries are greedily matched by amount and reference within a date window. The
unmatched remainder is classified:

| Bucket | Meaning |
|--------|---------|
| deposits in transit | book deposits not yet on the statement |
| outstanding checks | book payments not yet cleared |
| bank credits unbooked | interest/credits on the statement, not in the ledger |
| bank charges unbooked | fees/NSF on the statement, not in the ledger |

The reconciliation then holds:

```
adjusted_bank = bank_balance + Σ unmatched book entries (signed)
adjusted_book = book_balance + Σ unmatched bank entries (signed)
```

and the account is **reconciled** when the two adjusted balances agree.

## Usage

```bash
python cli.py --book ledger.csv --bank statement.csv \
    --book-balance 5000 --bank-balance 5200
```

CSV columns: `date,amount,reference,description`.

```python
from bankrec import Entry, reconcile

rec = reconcile(
    book_entries=[Entry.create("2026-05-31", 500, "DEP9")],
    bank_entries=[],
    book_balance=500, bank_balance=0,
)
rec.deposits_in_transit   # the unmatched $500 deposit
rec.reconciled            # True
```

## Tests

```bash
python -m pytest -q
```

Covers deposits in transit, outstanding checks, unbooked bank charges/interest,
the date-window match band, reference-preferred tie-breaking, and that a bank
entry is never matched twice.

## License

MIT © Ayon Dey
