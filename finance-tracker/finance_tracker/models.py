"""Core data models and business-logic helpers."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Optional

from finance_tracker.db import get_connection, init_db


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass
class Transaction:
    date: str          # YYYY-MM-DD
    type: str          # 'income' | 'expense'
    amount: float
    category: str
    description: str = ""
    id: Optional[int] = field(default=None)

    def validate(self) -> None:
        if self.type not in ("income", "expense"):
            raise ValueError(f"type must be 'income' or 'expense', got {self.type!r}")
        if self.amount <= 0:
            raise ValueError(f"amount must be positive, got {self.amount}")
        try:
            datetime.strptime(self.date, "%Y-%m-%d")
        except ValueError:
            raise ValueError(f"date must be YYYY-MM-DD, got {self.date!r}")
        if not self.category.strip():
            raise ValueError("category cannot be empty")


@dataclass
class RecurringRule:
    type: str
    amount: float
    category: str
    description: str
    day_of_month: int
    active: bool = True
    id: Optional[int] = field(default=None)


# ---------------------------------------------------------------------------
# Transaction CRUD
# ---------------------------------------------------------------------------

def add_transaction(tx: Transaction, db_path=None) -> int:
    """Insert a transaction and return its new id."""
    tx.validate()
    with get_connection(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO transactions (date, type, amount, category, description) "
            "VALUES (?, ?, ?, ?, ?)",
            (tx.date, tx.type, tx.amount, tx.category.strip(), tx.description.strip()),
        )
        return cur.lastrowid


def delete_transaction(tx_id: int, db_path=None) -> bool:
    """Delete a transaction by id. Returns True if a row was deleted."""
    with get_connection(db_path) as conn:
        cur = conn.execute("DELETE FROM transactions WHERE id = ?", (tx_id,))
        return cur.rowcount > 0


def list_transactions(
    *,
    year: Optional[int] = None,
    month: Optional[int] = None,
    category: Optional[str] = None,
    tx_type: Optional[str] = None,
    db_path=None,
) -> list[Transaction]:
    """Return transactions filtered by optional year/month/category/type."""
    clauses = []
    params: list = []

    if year and month:
        clauses.append("strftime('%Y-%m', date) = ?")
        params.append(f"{year:04d}-{month:02d}")
    elif year:
        clauses.append("strftime('%Y', date) = ?")
        params.append(f"{year:04d}")

    if category:
        clauses.append("lower(category) = lower(?)")
        params.append(category)

    if tx_type:
        clauses.append("type = ?")
        params.append(tx_type)

    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    sql = f"SELECT * FROM transactions {where} ORDER BY date DESC, id DESC"

    with get_connection(db_path) as conn:
        rows = conn.execute(sql, params).fetchall()

    return [
        Transaction(
            id=r["id"],
            date=r["date"],
            type=r["type"],
            amount=r["amount"],
            category=r["category"],
            description=r["description"],
        )
        for r in rows
    ]


# ---------------------------------------------------------------------------
# Summary / reports
# ---------------------------------------------------------------------------

def monthly_summary(year: int, month: int, db_path=None) -> dict:
    """Return income, expenses, net, and per-category breakdown for a month."""
    txs = list_transactions(year=year, month=month, db_path=db_path)

    income = sum(t.amount for t in txs if t.type == "income")
    expenses = sum(t.amount for t in txs if t.type == "expense")

    by_category: dict[str, float] = {}
    for t in txs:
        if t.type == "expense":
            by_category[t.category] = by_category.get(t.category, 0.0) + t.amount

    return {
        "year": year,
        "month": month,
        "income": income,
        "expenses": expenses,
        "net": income - expenses,
        "by_category": dict(sorted(by_category.items(), key=lambda x: -x[1])),
    }


def spending_report(db_path=None) -> dict:
    """Return an all-time spending breakdown by category."""
    sql = (
        "SELECT category, SUM(amount) as total "
        "FROM transactions WHERE type = 'expense' "
        "GROUP BY category ORDER BY total DESC"
    )
    with get_connection(db_path) as conn:
        rows = conn.execute(sql).fetchall()
    return {r["category"]: r["total"] for r in rows}


# ---------------------------------------------------------------------------
# Recurring rules
# ---------------------------------------------------------------------------

def add_recurring(rule: RecurringRule, db_path=None) -> int:
    with get_connection(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO recurring_rules "
            "(type, amount, category, description, day_of_month, active) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (rule.type, rule.amount, rule.category, rule.description,
             rule.day_of_month, int(rule.active)),
        )
        return cur.lastrowid


def list_recurring(db_path=None) -> list[RecurringRule]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM recurring_rules WHERE active = 1 ORDER BY id"
        ).fetchall()
    return [
        RecurringRule(
            id=r["id"],
            type=r["type"],
            amount=r["amount"],
            category=r["category"],
            description=r["description"],
            day_of_month=r["day_of_month"],
            active=bool(r["active"]),
        )
        for r in rows
    ]


def apply_recurring(year: int, month: int, db_path=None) -> int:
    """Post all active recurring rules as transactions for the given month.

    Returns the number of transactions inserted.
    """
    rules = list_recurring(db_path=db_path)
    count = 0
    for rule in rules:
        tx_date = f"{year:04d}-{month:02d}-{rule.day_of_month:02d}"
        tx = Transaction(
            date=tx_date,
            type=rule.type,
            amount=rule.amount,
            category=rule.category,
            description=rule.description or f"Recurring: {rule.category}",
        )
        add_transaction(tx, db_path=db_path)
        count += 1
    return count


# ---------------------------------------------------------------------------
# CSV import / export
# ---------------------------------------------------------------------------

CSV_HEADERS = ["date", "type", "amount", "category", "description"]


def export_csv(dest: Path, db_path=None) -> int:
    """Write all transactions to a CSV file. Returns row count."""
    txs = list_transactions(db_path=db_path)
    with dest.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_HEADERS)
        writer.writeheader()
        for t in txs:
            writer.writerow(
                {
                    "date": t.date,
                    "type": t.type,
                    "amount": t.amount,
                    "category": t.category,
                    "description": t.description,
                }
            )
    return len(txs)


def import_csv(src: Path, db_path=None) -> tuple[int, list[str]]:
    """Import transactions from a CSV file.

    Returns (rows_imported, list_of_error_strings).
    """
    imported = 0
    errors: list[str] = []

    with src.open("r", newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for lineno, row in enumerate(reader, start=2):  # 1-indexed, header = 1
            try:
                tx = Transaction(
                    date=row["date"].strip(),
                    type=row["type"].strip().lower(),
                    amount=float(row["amount"]),
                    category=row["category"].strip(),
                    description=row.get("description", "").strip(),
                )
                add_transaction(tx, db_path=db_path)
                imported += 1
            except Exception as exc:
                errors.append(f"Line {lineno}: {exc}")

    return imported, errors
