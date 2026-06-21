import pytest

from bankrec import Entry, reconcile


def e(date, amount, ref="", desc=""):
    return Entry.create(date, amount, ref, desc)


def test_perfect_match_reconciles():
    book = [e("2026-05-01", 1000, "DEP1"), e("2026-05-03", -200, "CHK100")]
    bank = [e("2026-05-01", 1000, "DEP1"), e("2026-05-03", -200, "CHK100")]
    rec = reconcile(book, bank, book_balance=800, bank_balance=800)
    assert len(rec.matched) == 2
    assert rec.reconciled
    assert rec.difference == 0.0


def test_deposit_in_transit():
    # a book deposit not yet on the bank statement
    book = [e("2026-05-31", 500, "DEP9")]
    bank = []
    rec = reconcile(book, bank, book_balance=500, bank_balance=0)
    assert len(rec.deposits_in_transit) == 1
    # adjusted bank = 0 + 500 = 500 == book balance
    assert rec.adjusted_bank == 500
    assert rec.reconciled


def test_outstanding_check():
    book = [e("2026-05-30", -300, "CHK200")]
    bank = []
    rec = reconcile(book, bank, book_balance=-300, bank_balance=0)
    assert len(rec.outstanding_checks) == 1
    assert rec.adjusted_bank == -300
    assert rec.reconciled


def test_bank_charge_not_yet_booked():
    # bank fee on the statement but not in the ledger
    book = []
    bank = [e("2026-05-31", -25, "FEE")]
    rec = reconcile(book, bank, book_balance=1000, bank_balance=975)
    assert len(rec.bank_charges_unbooked) == 1
    assert rec.adjusted_book == 975
    assert rec.reconciled


def test_bank_interest_not_yet_booked():
    book = []
    bank = [e("2026-05-31", 5, "INT")]
    rec = reconcile(book, bank, book_balance=1000, bank_balance=1005)
    assert len(rec.bank_credits_unbooked) == 1
    assert rec.adjusted_book == 1005
    assert rec.reconciled


def test_full_textbook_reconciliation():
    # book balance 5000; bank balance 5200
    # deposit in transit +400 (book only), outstanding check -250 (book only),
    # bank fee -50 (bank only)
    book = [
        e("2026-05-31", 400, "DEP-IN-TRANSIT"),
        e("2026-05-29", -250, "CHK300"),
    ]
    bank = [e("2026-05-31", -50, "FEE")]
    rec = reconcile(book, bank, book_balance=5000, bank_balance=5200)
    # adjusted bank = 5200 + 400 - 250 = 5350
    # adjusted book = 5000 - 50 = 4950 ... NOT equal -> not reconciled here
    assert rec.adjusted_bank == 5350
    assert rec.adjusted_book == 4950
    assert not rec.reconciled


def test_matches_within_date_window():
    book = [e("2026-05-01", 1000, "WIRE")]
    bank = [e("2026-05-04", 1000, "WIRE")]   # 3 days later
    rec = reconcile(book, bank, 1000, 1000, date_window=5)
    assert len(rec.matched) == 1


def test_does_not_match_outside_window():
    book = [e("2026-05-01", 1000, "WIRE")]
    bank = [e("2026-05-20", 1000, "WIRE")]   # 19 days later
    rec = reconcile(book, bank, 1000, 1000, date_window=5)
    assert len(rec.matched) == 0
    assert len(rec.deposits_in_transit) == 1


def test_amount_must_match_to_pair():
    book = [e("2026-05-01", 1000, "X")]
    bank = [e("2026-05-01", 999, "X")]
    rec = reconcile(book, bank, 1000, 999)
    assert len(rec.matched) == 0


def test_reference_preferred_when_amounts_collide():
    book = [e("2026-05-01", 100, "A")]
    bank = [
        e("2026-05-01", 100, "B"),   # same amount/date, wrong ref
        e("2026-05-02", 100, "A"),   # right ref, one day off
    ]
    rec = reconcile(book, bank, 0, 0)
    assert rec.matched[0].bank.reference == "A"


def test_greedy_does_not_reuse_bank_entry():
    book = [e("2026-05-01", 100, "A"), e("2026-05-01", 100, "A")]
    bank = [e("2026-05-01", 100, "A")]
    rec = reconcile(book, bank, 0, 0)
    assert len(rec.matched) == 1
    assert len(rec.deposits_in_transit) == 1
