# Expense Tracker App

A simple expense tracker that stores your spending, shows summaries, and gives savings recommendations.

## Setup

No extra dependencies are required. Use Python 3.9+.

## Commands

Initialize the database:

```bash
python app.py init
```

Add a new expense:

```bash
python app.py add --amount 12.50 --category Food --description "Groceries" --date 2026-05-18
```

List recent expenses:

```bash
python app.py list
```

Show a summary report:

```bash
python app.py report --category --monthly
```

Get savings recommendations:

```bash
python app.py recommend --monthly-income 4000 --goal-pct 20
```

## Notes

- The expense database is stored in `expenses.db` by default.
- Use `--db` to change the storage path.
- Use `python app.py init --force` to recreate the database.
