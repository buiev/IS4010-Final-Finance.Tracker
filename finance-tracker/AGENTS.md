# AGENTS.md — AI Collaboration Notes

This document describes how I used AI tools (specifically Claude) during the development of Finance Tracker, as required by the course guidelines.

---

## What I used AI for

### Initial scaffolding
I asked Claude to help me plan the project structure before writing a single line of code.  It suggested separating concerns into `db.py` (raw SQLite), `models.py` (business logic + data classes), and `cli.py` (argparse layer).  That separation turned out to be a genuinely good idea — it made the models completely testable without touching the CLI at all.

### Writing boilerplate I already knew how to write
Setting up `pyproject.toml` with entry points, and the GitHub Actions YAML, are things I understand but always have to look up.  I had Claude draft both, then reviewed them carefully.  I caught one issue: Claude initially used `setuptools.backends.legacy:build` as the build backend string, which is correct for modern setuptools, but I double-checked the syntax against the setuptools docs before committing.

### Test suite structure
Claude generated the initial test file.  I kept most of it but rewrote the fixture setup and added several edge-case tests (zero-amount, empty category, case-insensitive category filter) that were missing from the first draft.

---

## Where AI helped most

- **Boilerplate speed**: Writing the argparse parser, the ASCII table formatter, and the bar-chart helper would have taken me 30–40 minutes by hand.  With AI assistance it took about 10, with the extra time spent reading and verifying the output.
- **Test coverage breadth**: The AI thought to test CSV round-tripping end-to-end (export → import into a fresh DB), which I probably would have skipped as "obvious".  That test immediately caught a subtle ordering issue in the export.

---

## Where AI steered me wrong (or nearly wrong)

- **Over-engineering the recurring feature**: Claude's first suggestion for recurring transactions involved a separate "journal" ledger and idempotency keys to prevent double-posting.  That would have been appropriate for a production app, but it was overkill here and would have made the code much harder to explain.  I kept the simpler `apply_recurring` approach and noted the limitation in the README instead.
- **External dependencies**: Claude's initial draft imported `rich` for pretty terminal output.  I explicitly wanted zero runtime dependencies (the assignment's "polished, well-tested tool" goal doesn't require colour), so I replaced it with plain ASCII helpers.
- **Wrong argparse pattern**: The first CLI draft used `add_subparsers(required=True)` on Python 3.6 syntax that would have crashed on 3.9 in certain edge cases.  Reading the argparse docs fixed it.

---

## What I learned from the collaboration

Using AI for a project like this is most effective when you treat it like a fast first-draft generator rather than an oracle.  Every file it produced required a read-through and at least minor changes.  The biggest risk is accepting generated code that *looks* correct but has subtle issues — especially in configuration files and test fixtures, where the AI can produce plausible-but-wrong output confidently.

The discipline of reviewing every diff before committing (rather than bulk-accepting) was the most important practice.
