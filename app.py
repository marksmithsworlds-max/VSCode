from argparse import ArgumentParser, Namespace
from datetime import datetime
from pathlib import Path
from typing import Optional

from storage import ExpenseStorage

DB_PATH = Path("expenses.db")


def parse_args() -> Namespace:
    parser = ArgumentParser(description="Expense tracker with savings recommendations")
    parser.add_argument("--db", default=str(DB_PATH), help="Path to the expense database file")

    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init", help="Initialize the expense database")
    init_parser.add_argument("--force", action="store_true", help="Recreate the database if it already exists")

    add_parser = subparsers.add_parser("add", help="Add a new expense")
    add_parser.add_argument("--amount", type=float, required=True, help="Expense amount")
    add_parser.add_argument("--category", required=True, help="Expense category")
    add_parser.add_argument("--description", default="", help="Expense description")
    add_parser.add_argument("--date", default=datetime.today().strftime("%Y-%m-%d"), help="Expense date in YYYY-MM-DD format")

    list_parser = subparsers.add_parser("list", help="List all recorded expenses")
    list_parser.add_argument("--limit", type=int, default=50, help="Maximum number of expenses to show")

    report_parser = subparsers.add_parser("report", help="Show a spending summary report")
    report_parser.add_argument("--category", action="store_true", help="Include category breakdown")
    report_parser.add_argument("--monthly", action="store_true", help="Include monthly totals")

    recommend_parser = subparsers.add_parser("recommend", help="Get savings recommendations")
    recommend_parser.add_argument("--monthly-income", type=float, help="Your monthly income")
    recommend_parser.add_argument("--goal-pct", type=float, default=20.0, help="Savings goal percentage of income")

    return parser.parse_args()


def format_currency(value: float) -> str:
    return f"${value:,.2f}"


def run() -> None:
    args = parse_args()
    storage = ExpenseStorage(Path(args.db))

    if args.command == "init":
        storage.init_db(force=args.force)
        print(f"Initialized database at {args.db}")
        return

    if args.command == "add":
        try:
            storage.add_expense(
                amount=args.amount,
                category=args.category,
                description=args.description,
                date=args.date,
            )
            print(f"Added expense {format_currency(args.amount)} in category '{args.category}'")
        except ValueError as exc:
            print(f"Error: {exc}")
        return

    if args.command == "list":
        expenses = storage.list_expenses(limit=args.limit)
        if not expenses:
            print("No expenses found. Use 'init' then add your first expense.")
            return

        print("Recent expenses:")
        for expense in expenses:
            print(
                f"{expense['date']} | {expense['category']:<12} | {format_currency(expense['amount']):>10} | {expense['description']}"
            )
        return

    if args.command == "report":
        summary = storage.get_summary()
        if summary['total'] == 0:
            print("No expenses found. Add expenses to see a report.")
            return

        print("Spending summary")
        print("--------------")
        print(f"Total spent: {format_currency(summary['total'])}")
        print(f"Expense count: {summary['count']}")

        if args.category:
            print("\nCategory breakdown:")
            for category, amount in summary['by_category'].items():
                share = amount / summary['total'] * 100
                print(f"  {category:<12} {format_currency(amount):>10} ({share:.1f}%)")

        if args.monthly:
            print("\nMonthly totals:")
            for month, amount in summary['by_month'].items():
                print(f"  {month}: {format_currency(amount)}")
        return

    if args.command == "recommend":
        if not storage.has_expenses():
            print("No expenses found. Add expenses before asking for recommendations.")
            return

        advice = storage.get_recommendations(monthly_income=args.monthly_income, savings_goal_pct=args.goal_pct)
        print("Savings recommendations")
        print("----------------------")
        for line in advice:
            print(f"- {line}")
        return


if __name__ == "__main__":
    run()
