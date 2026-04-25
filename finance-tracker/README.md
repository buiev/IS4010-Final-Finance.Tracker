# 💰 Finance Tracker

A personal finance command-line tool written in Python.  Track income and expenses, view monthly summaries, manage recurring transactions, generate spending reports, and import/export your data as CSV — all from your terminal, with no external dependencies.

[![CI](https://github.com/YOUR_USERNAME/finance-tracker/actions/workflows/ci.yml/badge.svg)](https://github.com/YOUR_USERNAME/finance-tracker/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.9%2B-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## What it does

Finance Tracker stores your financial transactions in a local SQLite database (`~/.finance_tracker.db` by default).  You can record income and expenses with custom categories, then immediately query summaries, trends, and reports — without signing up for any service or sending data anywhere.

Key features:

- **Add / delete transactions** with date, type, amount, category, and description
- **Monthly summary** — income, expenses, net balance, and a visual bar chart of spending by category
- **All-time spending report** — ranked by category with percentage breakdown
- **Recurring rules** — define monthly bills or paycheques once and apply them in bulk
- **CSV import / export** — migrate data or back it up with a single command
- **Fully offline** — pure Python stdlib, no pip dependencies at runtime

---

## Installation

### Prerequisites

- Python 3.9 or later
- `pip` (comes with Python)

### Steps

```bash
# 1. Clone the repo
git clone https://github.com/YOUR_USERNAME/finance-tracker.git
cd finance-tracker

# 2. Install the package (editable mode is fine for personal use)
pip install -e .

# 3. Verify
finance-tracker --version
```

The database file (`~/.finance_tracker.db`) is created automatically on first run.

---

## Usage

```
finance-tracker <command> [options]
```

### Commands at a glance

| Command | Description |
|---|---|
| `add` | Add an income or expense transaction |
| `delete` | Delete a transaction by ID |
| `list` | List transactions (filterable) |
| `summary` | Monthly income/expense summary |
| `report` | All-time spending report by category |
| `recurring add` | Create a recurring monthly rule |
| `recurring list` | Show active recurring rules |
| `recurring apply` | Post a month's recurring transactions |
| `export` | Export all transactions to CSV |
| `import` | Import transactions from CSV |

Run `finance-tracker <command> --help` for detailed options.

---

## Examples

### 1. Record daily transactions

```bash
# Log a paycheque
finance-tracker add income 3200 Salary -d "May paycheque" --date 2025-05-01

# Log a bill
finance-tracker add expense 1200 Rent -d "May rent" --date 2025-05-01

# Log a quick purchase (date defaults to today)
finance-tracker add expense 4.50 Coffee -d "Flat white"
```

### 2. Browse and summarise

```bash
# List all transactions
finance-tracker list

# Filter to expenses this month
finance-tracker list --type expense --year 2025 --month 5

# Monthly summary for May 2025
finance-tracker summary --year 2025 --month 5
```

**Example output:**

```
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  Monthly Summary — May 2025
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  Income   :   $3,200.00
  Expenses :   $1,204.50
  Net      :   $1,995.50  ▲ surplus
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  Spending by Category:
  Rent                ████████████████████    $1,200.00
  Coffee              █                          $4.50
```

### 3. Manage recurring bills

```bash
# Define a monthly rent transaction on the 1st of each month
finance-tracker recurring add expense 1200 Rent --day 1 -d "Monthly rent"

# Define a Netflix subscription on the 15th
finance-tracker recurring add expense 15.99 Subscriptions --day 15 -d "Netflix"

# List your rules
finance-tracker recurring list

# Apply them all for June 2025 (creates the actual transactions)
finance-tracker recurring apply --year 2025 --month 6
```

### 4. All-time spending report

```bash
finance-tracker report
```

```
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  All-Time Spending Report
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  Rent                ████████████████████   $3,600.00  52.3%
  Groceries           ████████               $1,200.00  17.4%
  Dining Out          █████                    $750.00  10.9%
  Transport           ████                     $600.00   8.7%
  Subscriptions       ██                       $240.00   3.5%
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  Total                                      $6,390.00  100.0%
```

### 5. CSV import / export

```bash
# Back up everything
finance-tracker export backup.csv

# Import from a bank export or another device
finance-tracker import bank_statement.csv
```

The CSV format is:

```csv
date,type,amount,category,description
2025-05-01,income,3200.0,Salary,May paycheque
2025-05-01,expense,1200.0,Rent,May rent
```

---

## Running the tests

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run all tests
pytest
```

The test suite has 25+ tests covering validation, CRUD operations, monthly summaries, recurring rules, CSV round-trips, and CLI integration.

---

## Project structure

```
finance-tracker/
├── finance_tracker/
│   ├── __init__.py      # Package version
│   ├── db.py            # SQLite connection and schema initialisation
│   ├── models.py        # Data classes and business logic
│   └── cli.py           # argparse CLI entry point
├── tests/
│   └── test_finance_tracker.py
├── .github/
│   └── workflows/
│       └── ci.yml       # GitHub Actions (runs pytest on every push)
├── pyproject.toml
├── README.md
└── AGENTS.md
```

---

## Known limitations & future ideas

- **No multi-currency support** — all amounts are stored as plain floats.
- **No recurring deactivation command yet** — you can set `active = 0` directly in the DB for now.
- Future ideas: budget targets per category, charts via matplotlib, web dashboard, iCloud/Dropbox sync.

---

## License

MIT © 2025
