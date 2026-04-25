"""Pytest test suite for Finance Tracker."""

from __future__ import annotations

import csv
import tempfile
from pathlib import Path

import pytest

from finance_tracker.db import init_db
from finance_tracker.models import (
    Transaction,
    RecurringRule,
    add_transaction,
    delete_transaction,
    list_transactions,
    monthly_summary,
    spending_report,
    add_recurring,
    list_recurring,
    apply_recurring,
    export_csv,
    import_csv,
)
from finance_tracker.cli import main


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def db(tmp_path):
    """Provide a fresh, initialised SQLite database for each test."""
    db_file = tmp_path / "test.db"
    init_db(db_file)
    return db_file


# ---------------------------------------------------------------------------
# Transaction validation
# ---------------------------------------------------------------------------

class TestTransactionValidation:
    def test_valid_income(self):
        tx = Transaction(date="2024-03-15", type="income", amount=1500.0, category="Salary")
        tx.validate()  # should not raise

    def test_invalid_type_raises(self):
        tx = Transaction(date="2024-03-15", type="gift", amount=50.0, category="Other")
        with pytest.raises(ValueError, match="type must be"):
            tx.validate()

    def test_negative_amount_raises(self):
        tx = Transaction(date="2024-03-15", type="expense", amount=-10.0, category="Food")
        with pytest.raises(ValueError, match="amount must be positive"):
            tx.validate()

    def test_zero_amount_raises(self):
        tx = Transaction(date="2024-03-15", type="expense", amount=0.0, category="Food")
        with pytest.raises(ValueError, match="amount must be positive"):
            tx.validate()

    def test_bad_date_format_raises(self):
        tx = Transaction(date="15/03/2024", type="expense", amount=10.0, category="Food")
        with pytest.raises(ValueError, match="date must be YYYY-MM-DD"):
            tx.validate()

    def test_empty_category_raises(self):
        tx = Transaction(date="2024-03-15", type="expense", amount=10.0, category="   ")
        with pytest.raises(ValueError, match="category cannot be empty"):
            tx.validate()


# ---------------------------------------------------------------------------
# Add / delete / list
# ---------------------------------------------------------------------------

class TestCRUD:
    def test_add_and_list(self, db):
        tx = Transaction(date="2024-04-01", type="expense", amount=50.0, category="Groceries")
        tx_id = add_transaction(tx, db_path=db)
        assert tx_id is not None

        results = list_transactions(db_path=db)
        assert len(results) == 1
        assert results[0].amount == 50.0
        assert results[0].category == "Groceries"

    def test_delete_existing(self, db):
        tx_id = add_transaction(
            Transaction(date="2024-04-01", type="expense", amount=20.0, category="Coffee"),
            db_path=db,
        )
        deleted = delete_transaction(tx_id, db_path=db)
        assert deleted is True
        assert list_transactions(db_path=db) == []

    def test_delete_nonexistent(self, db):
        deleted = delete_transaction(9999, db_path=db)
        assert deleted is False

    def test_filter_by_type(self, db):
        add_transaction(Transaction("2024-04-01", "income", 1000.0, "Salary"), db_path=db)
        add_transaction(Transaction("2024-04-02", "expense", 30.0, "Coffee"), db_path=db)

        incomes = list_transactions(tx_type="income", db_path=db)
        assert len(incomes) == 1
        assert incomes[0].type == "income"

    def test_filter_by_month(self, db):
        add_transaction(Transaction("2024-03-10", "expense", 100.0, "Rent"), db_path=db)
        add_transaction(Transaction("2024-04-10", "expense", 200.0, "Rent"), db_path=db)

        march = list_transactions(year=2024, month=3, db_path=db)
        assert len(march) == 1
        assert march[0].amount == 100.0

    def test_filter_by_category_case_insensitive(self, db):
        add_transaction(Transaction("2024-04-01", "expense", 15.0, "Coffee"), db_path=db)
        add_transaction(Transaction("2024-04-02", "expense", 40.0, "Groceries"), db_path=db)

        results = list_transactions(category="coffee", db_path=db)
        assert len(results) == 1
        assert results[0].category == "Coffee"


# ---------------------------------------------------------------------------
# Monthly summary
# ---------------------------------------------------------------------------

class TestMonthlySummary:
    def test_summary_correct_totals(self, db):
        add_transaction(Transaction("2024-05-01", "income", 3000.0, "Salary"), db_path=db)
        add_transaction(Transaction("2024-05-05", "expense", 500.0, "Rent"), db_path=db)
        add_transaction(Transaction("2024-05-10", "expense", 200.0, "Groceries"), db_path=db)

        s = monthly_summary(2024, 5, db_path=db)
        assert s["income"] == 3000.0
        assert s["expenses"] == 700.0
        assert s["net"] == 2300.0

    def test_summary_empty_month(self, db):
        s = monthly_summary(2024, 1, db_path=db)
        assert s["income"] == 0.0
        assert s["expenses"] == 0.0
        assert s["net"] == 0.0

    def test_summary_by_category(self, db):
        add_transaction(Transaction("2024-06-01", "expense", 100.0, "Food"), db_path=db)
        add_transaction(Transaction("2024-06-02", "expense", 200.0, "Food"), db_path=db)
        add_transaction(Transaction("2024-06-03", "expense", 50.0, "Transport"), db_path=db)

        s = monthly_summary(2024, 6, db_path=db)
        assert s["by_category"]["Food"] == 300.0
        assert s["by_category"]["Transport"] == 50.0


# ---------------------------------------------------------------------------
# Spending report
# ---------------------------------------------------------------------------

class TestSpendingReport:
    def test_report_totals(self, db):
        add_transaction(Transaction("2024-01-01", "expense", 100.0, "Food"), db_path=db)
        add_transaction(Transaction("2024-02-01", "expense", 200.0, "Food"), db_path=db)
        add_transaction(Transaction("2024-01-01", "expense", 300.0, "Rent"), db_path=db)

        report = spending_report(db_path=db)
        assert report["Food"] == 300.0
        assert report["Rent"] == 300.0

    def test_report_excludes_income(self, db):
        add_transaction(Transaction("2024-01-01", "income", 1000.0, "Salary"), db_path=db)
        report = spending_report(db_path=db)
        assert "Salary" not in report


# ---------------------------------------------------------------------------
# Recurring rules
# ---------------------------------------------------------------------------

class TestRecurring:
    def test_add_and_list_recurring(self, db):
        rule = RecurringRule(
            type="expense", amount=1200.0, category="Rent", description="Monthly rent", day_of_month=1
        )
        rule_id = add_recurring(rule, db_path=db)
        assert rule_id is not None

        rules = list_recurring(db_path=db)
        assert len(rules) == 1
        assert rules[0].category == "Rent"

    def test_apply_recurring_creates_transactions(self, db):
        rule = RecurringRule(
            type="expense", amount=500.0, category="Utilities", description="", day_of_month=15
        )
        add_recurring(rule, db_path=db)
        count = apply_recurring(2024, 7, db_path=db)
        assert count == 1

        txs = list_transactions(year=2024, month=7, db_path=db)
        assert len(txs) == 1
        assert txs[0].date == "2024-07-15"
        assert txs[0].amount == 500.0


# ---------------------------------------------------------------------------
# CSV import / export
# ---------------------------------------------------------------------------

class TestCSV:
    def test_round_trip(self, db, tmp_path):
        add_transaction(Transaction("2024-08-01", "income", 2000.0, "Freelance", "Project A"), db_path=db)
        add_transaction(Transaction("2024-08-05", "expense", 75.0, "Books", "Python book"), db_path=db)

        csv_file = tmp_path / "export.csv"
        exported = export_csv(csv_file, db_path=db)
        assert exported == 2

        # Import into a fresh DB
        db2 = tmp_path / "import.db"
        init_db(db2)
        imported, errors = import_csv(csv_file, db_path=db2)
        assert imported == 2
        assert errors == []

        txs = list_transactions(db_path=db2)
        assert len(txs) == 2

    def test_import_invalid_rows_reported(self, db, tmp_path):
        csv_file = tmp_path / "bad.csv"
        csv_file.write_text("date,type,amount,category,description\n"
                            "not-a-date,expense,50.0,Food,\n")
        imported, errors = import_csv(csv_file, db_path=db)
        assert imported == 0
        assert len(errors) == 1
        assert "Line 2" in errors[0]

    def test_export_creates_file_with_headers(self, db, tmp_path):
        add_transaction(Transaction("2024-09-01", "expense", 10.0, "Coffee"), db_path=db)
        csv_file = tmp_path / "out.csv"
        export_csv(csv_file, db_path=db)

        with csv_file.open() as fh:
            reader = csv.DictReader(fh)
            rows = list(reader)
        assert len(rows) == 1
        assert rows[0]["category"] == "Coffee"


# ---------------------------------------------------------------------------
# CLI integration tests
# ---------------------------------------------------------------------------

class TestCLI:
    def test_cli_add_and_list(self, db, capsys):
        main(["add", "expense", "42.5", "Entertainment", "-d", "Cinema"], db_path=db)
        captured = capsys.readouterr()
        assert "Added" in captured.out

        main(["list"], db_path=db)
        captured = capsys.readouterr()
        assert "Entertainment" in captured.out

    def test_cli_summary(self, db, capsys):
        main(["add", "income", "3000", "Salary", "--date", "2024-11-01"], db_path=db)
        main(["add", "expense", "800", "Rent", "--date", "2024-11-01"], db_path=db)
        main(["summary", "--year", "2024", "--month", "11"], db_path=db)
        out = capsys.readouterr().out
        assert "3,000.00" in out
        assert "800.00" in out

    def test_cli_report(self, db, capsys):
        main(["add", "expense", "100", "Food"], db_path=db)
        main(["report"], db_path=db)
        out = capsys.readouterr().out
        assert "Food" in out

    def test_cli_delete(self, db, capsys):
        main(["add", "expense", "10", "Coffee", "--date", "2024-10-01"], db_path=db)
        txs = list_transactions(db_path=db)
        tx_id = txs[0].id
        main(["delete", str(tx_id)], db_path=db)
        out = capsys.readouterr().out
        assert "Deleted" in out
        assert list_transactions(db_path=db) == []

    def test_cli_export_import(self, db, tmp_path, capsys):
        main(["add", "income", "500", "Bonus", "--date", "2024-12-01"], db_path=db)
        csv_path = str(tmp_path / "data.csv")
        main(["export", csv_path], db_path=db)
        out = capsys.readouterr().out
        assert "Exported" in out

        db2 = tmp_path / "new.db"
        init_db(db2)
        main(["import", csv_path], db_path=db2)
        out2 = capsys.readouterr().out
        assert "Imported" in out2
