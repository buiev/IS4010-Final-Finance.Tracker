"""Command-line interface for Finance Tracker."""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path
from typing import Optional

from finance_tracker import __version__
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


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------

def _money(amount: float) -> str:
    return f"${amount:,.2f}"


def _bar(amount: float, max_amount: float, width: int = 30) -> str:
    if max_amount == 0:
        return ""
    filled = int(round(width * amount / max_amount))
    return "█" * filled + "░" * (width - filled)


def _print_table(rows: list[dict], cols: list[tuple[str, str, int]]) -> None:
    """Print a simple ASCII table.

    cols: list of (key, header, width)
    """
    header = "  ".join(h.ljust(w) for _, h, w in cols)
    sep = "  ".join("-" * w for _, _, w in cols)
    print(header)
    print(sep)
    for row in rows:
        line = "  ".join(str(row.get(k, "")).ljust(w)[:w] for k, _, w in cols)
        print(line)


# ---------------------------------------------------------------------------
# Sub-command handlers
# ---------------------------------------------------------------------------

def cmd_add(args: argparse.Namespace, db_path=None) -> None:
    tx = Transaction(
        date=args.date or date.today().isoformat(),
        type=args.type,
        amount=args.amount,
        category=args.category,
        description=args.description or "",
    )
    try:
        tx_id = add_transaction(tx, db_path=db_path)
        sign = "+" if tx.type == "income" else "-"
        print(f"✓ Added #{tx_id}  {sign}{_money(tx.amount)}  [{tx.category}]  {tx.date}")
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


def cmd_delete(args: argparse.Namespace, db_path=None) -> None:
    if delete_transaction(args.id, db_path=db_path):
        print(f"✓ Deleted transaction #{args.id}")
    else:
        print(f"No transaction with id {args.id}.", file=sys.stderr)
        sys.exit(1)


def cmd_list(args: argparse.Namespace, db_path=None) -> None:
    txs = list_transactions(
        year=args.year,
        month=args.month,
        category=args.category,
        tx_type=args.type,
        db_path=db_path,
    )
    if not txs:
        print("No transactions found.")
        return

    rows = [
        {
            "id": t.id,
            "date": t.date,
            "type": t.type,
            "amount": _money(t.amount),
            "category": t.category,
            "description": (t.description or "")[:40],
        }
        for t in txs
    ]
    cols = [
        ("id", "ID", 6),
        ("date", "Date", 12),
        ("type", "Type", 8),
        ("amount", "Amount", 12),
        ("category", "Category", 18),
        ("description", "Description", 40),
    ]
    _print_table(rows, cols)
    print(f"\n{len(txs)} transaction(s)")


def cmd_summary(args: argparse.Namespace, db_path=None) -> None:
    today = date.today()
    year = args.year or today.year
    month = args.month or today.month

    s = monthly_summary(year, month, db_path=db_path)
    month_name = date(year, month, 1).strftime("%B %Y")

    print(f"\n{'━' * 44}")
    print(f"  Monthly Summary — {month_name}")
    print(f"{'━' * 44}")
    print(f"  Income   : {_money(s['income']):>12}")
    print(f"  Expenses : {_money(s['expenses']):>12}")
    print(f"  Net      : {_money(s['net']):>12}  {'▲ surplus' if s['net'] >= 0 else '▼ deficit'}")
    print(f"{'━' * 44}")

    if s["by_category"]:
        print("\n  Spending by Category:")
        max_val = max(s["by_category"].values()) if s["by_category"] else 1
        for cat, total in s["by_category"].items():
            bar = _bar(total, max_val, width=20)
            print(f"  {cat:<18}  {bar}  {_money(total):>10}")
    print()


def cmd_report(args: argparse.Namespace, db_path=None) -> None:
    report = spending_report(db_path=db_path)
    if not report:
        print("No expense data yet.")
        return

    grand_total = sum(report.values())
    max_val = max(report.values())

    print(f"\n{'━' * 52}")
    print(f"  All-Time Spending Report")
    print(f"{'━' * 52}")
    for cat, total in report.items():
        pct = 100 * total / grand_total
        bar = _bar(total, max_val, width=20)
        print(f"  {cat:<18}  {bar}  {_money(total):>10}  {pct:4.1f}%")
    print(f"{'━' * 52}")
    print(f"  {'Total':<18}  {'':20}  {_money(grand_total):>10}  100.0%")
    print()


def cmd_recurring(args: argparse.Namespace, db_path=None) -> None:
    sub = args.recurring_cmd

    if sub == "add":
        rule = RecurringRule(
            type=args.type,
            amount=args.amount,
            category=args.category,
            description=args.description or "",
            day_of_month=args.day,
        )
        rule_id = add_recurring(rule, db_path=db_path)
        print(f"✓ Recurring rule #{rule_id} created — {_money(rule.amount)} [{rule.category}] on day {rule.day_of_month}")

    elif sub == "list":
        rules = list_recurring(db_path=db_path)
        if not rules:
            print("No active recurring rules.")
            return
        rows = [
            {
                "id": r.id,
                "type": r.type,
                "amount": _money(r.amount),
                "category": r.category,
                "day": r.day_of_month,
                "description": (r.description or "")[:30],
            }
            for r in rules
        ]
        cols = [
            ("id", "ID", 5),
            ("type", "Type", 8),
            ("amount", "Amount", 12),
            ("category", "Category", 18),
            ("day", "Day", 4),
            ("description", "Description", 30),
        ]
        _print_table(rows, cols)

    elif sub == "apply":
        today = date.today()
        year = args.year or today.year
        month = args.month or today.month
        count = apply_recurring(year, month, db_path=db_path)
        print(f"✓ Applied {count} recurring transaction(s) for {year}-{month:02d}")


def cmd_export(args: argparse.Namespace, db_path=None) -> None:
    dest = Path(args.file)
    count = export_csv(dest, db_path=db_path)
    print(f"✓ Exported {count} transaction(s) to {dest}")


def cmd_import(args: argparse.Namespace, db_path=None) -> None:
    src = Path(args.file)
    if not src.exists():
        print(f"File not found: {src}", file=sys.stderr)
        sys.exit(1)
    imported, errors = import_csv(src, db_path=db_path)
    print(f"✓ Imported {imported} transaction(s)")
    for err in errors:
        print(f"  ⚠  {err}", file=sys.stderr)


# ---------------------------------------------------------------------------
# Parser construction
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="finance-tracker",
        description="A personal finance CLI — track income, expenses, and trends.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    sub = parser.add_subparsers(dest="command", metavar="<command>")
    sub.required = True

    # --- add ---
    p_add = sub.add_parser("add", help="Add an income or expense transaction")
    p_add.add_argument("type", choices=["income", "expense"])
    p_add.add_argument("amount", type=float, help="Positive dollar amount")
    p_add.add_argument("category", help="Category label, e.g. 'Rent', 'Salary'")
    p_add.add_argument("-d", "--description", default="", help="Optional description")
    p_add.add_argument("--date", default=None, help="Date YYYY-MM-DD (default: today)")

    # --- delete ---
    p_del = sub.add_parser("delete", help="Delete a transaction by ID")
    p_del.add_argument("id", type=int, help="Transaction ID")

    # --- list ---
    p_list = sub.add_parser("list", help="List transactions with optional filters")
    p_list.add_argument("--year", type=int, default=None)
    p_list.add_argument("--month", type=int, default=None, choices=range(1, 13), metavar="MONTH")
    p_list.add_argument("--category", default=None)
    p_list.add_argument("--type", dest="type", choices=["income", "expense"], default=None)

    # --- summary ---
    p_sum = sub.add_parser("summary", help="Monthly income/expense summary")
    p_sum.add_argument("--year", type=int, default=None)
    p_sum.add_argument("--month", type=int, default=None, choices=range(1, 13), metavar="MONTH")

    # --- report ---
    sub.add_parser("report", help="All-time spending report by category")

    # --- recurring ---
    p_rec = sub.add_parser("recurring", help="Manage recurring transactions")
    rec_sub = p_rec.add_subparsers(dest="recurring_cmd", metavar="<subcommand>")
    rec_sub.required = True

    p_rec_add = rec_sub.add_parser("add", help="Add a recurring rule")
    p_rec_add.add_argument("type", choices=["income", "expense"])
    p_rec_add.add_argument("amount", type=float)
    p_rec_add.add_argument("category")
    p_rec_add.add_argument("--day", type=int, required=True, help="Day of month (1-28)")
    p_rec_add.add_argument("-d", "--description", default="")

    rec_sub.add_parser("list", help="List active recurring rules")

    p_rec_apply = rec_sub.add_parser("apply", help="Post recurring transactions for a month")
    p_rec_apply.add_argument("--year", type=int, default=None)
    p_rec_apply.add_argument("--month", type=int, default=None, choices=range(1, 13), metavar="MONTH")

    # --- export ---
    p_export = sub.add_parser("export", help="Export all transactions to CSV")
    p_export.add_argument("file", help="Output CSV path")

    # --- import ---
    p_import = sub.add_parser("import", help="Import transactions from CSV")
    p_import.add_argument("file", help="Input CSV path")

    return parser


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

HANDLERS = {
    "add": cmd_add,
    "delete": cmd_delete,
    "list": cmd_list,
    "summary": cmd_summary,
    "report": cmd_report,
    "recurring": cmd_recurring,
    "export": cmd_export,
    "import": cmd_import,
}


def main(argv=None, db_path=None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)

    # Initialise DB on every run (idempotent)
    init_db(db_path)

    handler = HANDLERS.get(args.command)
    if handler:
        handler(args, db_path=db_path)


if __name__ == "__main__":
    main()
