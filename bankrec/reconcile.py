"""Two-column bank reconciliation.

Matches each ledger (book) entry to a bank-statement entry by amount and
reference within a date window, then classifies the leftovers:

* unmatched book deposits (amount > 0)  -> deposits in transit
* unmatched book payments (amount < 0)  -> outstanding checks
* unmatched bank credits (amount > 0)   -> interest / credits not yet booked
* unmatched bank debits  (amount < 0)   -> bank charges / NSF not yet booked

The classic reconciliation then holds:

    adjusted_bank = bank_balance + Σ unmatched book entries (signed)
    adjusted_book = book_balance + Σ unmatched bank entries (signed)

and the account is reconciled when the two adjusted balances agree.
Pure standard library.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import List, Optional, Sequence, Tuple, Union

DateLike = Union[str, date, datetime]


def _to_date(value: DateLike) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return datetime.strptime(str(value).strip(), "%Y-%m-%d").date()


@dataclass(frozen=True)
class Entry:
    date: date
    amount: float       # signed: + credit/deposit, - debit/payment
    reference: str = ""
    description: str = ""

    @classmethod
    def create(cls, date: DateLike, amount: float, reference: str = "",
               description: str = "") -> "Entry":
        return cls(_to_date(date), float(amount), str(reference),
                   str(description))


@dataclass(frozen=True)
class MatchPair:
    book: Entry
    bank: Entry


@dataclass(frozen=True)
class Reconciliation:
    matched: Tuple[MatchPair, ...] = field(default=())
    deposits_in_transit: Tuple[Entry, ...] = field(default=())
    outstanding_checks: Tuple[Entry, ...] = field(default=())
    bank_credits_unbooked: Tuple[Entry, ...] = field(default=())
    bank_charges_unbooked: Tuple[Entry, ...] = field(default=())
    book_balance: float = 0.0
    bank_balance: float = 0.0
    adjusted_book: float = 0.0
    adjusted_bank: float = 0.0

    @property
    def difference(self) -> float:
        return round(self.adjusted_bank - self.adjusted_book, 2)

    @property
    def reconciled(self) -> bool:
        return abs(self.difference) < 0.005


def _candidate_score(book: Entry, bank: Entry, date_window: int) -> Optional[int]:
    """Lower is better. None means not a candidate."""
    if abs(book.amount - bank.amount) > 1e-6:
        return None
    days = abs((book.date - bank.date).days)
    if days > date_window:
        return None
    # exact-reference matches are preferred, then closeness in date
    ref_match = (book.reference and book.reference == bank.reference)
    return (0 if ref_match else 1) * 1000 + days


def reconcile(book_entries: Sequence[Entry], bank_entries: Sequence[Entry],
              book_balance: float, bank_balance: float,
              date_window: int = 5) -> Reconciliation:
    """Greedily match entries and produce the reconciliation."""
    bank_remaining = list(bank_entries)
    matched: List[MatchPair] = []
    unmatched_book: List[Entry] = []

    for book in book_entries:
        best_idx = None
        best_score = None
        for idx, bank in enumerate(bank_remaining):
            score = _candidate_score(book, bank, date_window)
            if score is None:
                continue
            if best_score is None or score < best_score:
                best_score = score
                best_idx = idx
        if best_idx is None:
            unmatched_book.append(book)
        else:
            matched.append(MatchPair(book, bank_remaining.pop(best_idx)))

    deposits_in_transit = tuple(e for e in unmatched_book if e.amount > 0)
    outstanding_checks = tuple(e for e in unmatched_book if e.amount < 0)
    bank_credits = tuple(e for e in bank_remaining if e.amount > 0)
    bank_charges = tuple(e for e in bank_remaining if e.amount < 0)

    adjusted_bank = bank_balance + sum(e.amount for e in unmatched_book)
    adjusted_book = book_balance + sum(e.amount for e in bank_remaining)

    return Reconciliation(
        matched=tuple(matched),
        deposits_in_transit=deposits_in_transit,
        outstanding_checks=outstanding_checks,
        bank_credits_unbooked=bank_credits,
        bank_charges_unbooked=bank_charges,
        book_balance=round(book_balance, 2),
        bank_balance=round(bank_balance, 2),
        adjusted_book=round(adjusted_book, 2),
        adjusted_bank=round(adjusted_bank, 2),
    )
