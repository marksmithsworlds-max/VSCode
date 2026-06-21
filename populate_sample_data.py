#!/usr/bin/env python3
"""
Populate the database with sample data for visualization.
Run: python3 populate_sample_data.py
"""

from pathlib import Path
from storage import ExpenseStorage
from datetime import datetime, timedelta

DB_PATH = Path("expenses.db")
storage = ExpenseStorage(DB_PATH)

# Initialize database
storage.init_db()

print("🌱 Populating sample data...\n")

# ===== Create Categories =====
print("📂 Creating categories...")

categories_data = [
    ("Food", "Groceries, restaurants, dining out", "#E74C3C"),
    ("Transportation", "Gas, transit, parking, uber", "#3498DB"),
    ("Entertainment", "Movies, games, hobbies", "#9B59B6"),
    ("Shopping", "Clothes, general retail", "#F39C12"),
    ("Utilities", "Electric, water, internet", "#27AE60"),
    ("Healthcare", "Doctor, pharmacy, fitness", "#E67E22"),
]

categories_map = {}
for name, desc, color in categories_data:
    try:
        cat = storage.add_category(name, desc, color)
        categories_map[name] = cat.id
        print(f"  ✓ {name} (ID: {cat.id})")
    except ValueError as e:
        # Category might already exist
        existing = storage.get_category_by_name(name)
        if existing:
            categories_map[name] = existing["id"]
            print(f"  ℹ {name} already exists (ID: {existing['id']})")

# ===== Create Monthly Budgets =====
print("\n💰 Creating budgets for May 2026...")

budgets_data = {
    "Food": 500.0,
    "Transportation": 200.0,
    "Entertainment": 150.0,
    "Shopping": 300.0,
    "Utilities": 150.0,
    "Healthcare": 100.0,
}

for category_name, budget_amount in budgets_data.items():
    try:
        budget = storage.add_budget(
            category_id=categories_map[category_name],
            monthly_limit=budget_amount,
            year_month="2026-05",
        )
        print(f"  ✓ {category_name}: ${budget_amount:.2f}")
    except ValueError as e:
        print(f"  ℹ {category_name} budget already exists")

# ===== Add Sample Expenses =====
print("\n💸 Adding sample expenses for May 2026...\n")

today = datetime.now()
expenses_data = [
    # Food expenses (spending heavily - $480)
    ("2026-05-01", "Food", 45.50, "Safeway - Groceries"),
    ("2026-05-03", "Food", 32.00, "Starbucks & lunch"),
    ("2026-05-05", "Food", 65.00, "Restaurant dinner"),
    ("2026-05-07", "Food", 28.50, "Grocery shopping"),
    ("2026-05-09", "Food", 55.00, "Costco run"),
    ("2026-05-11", "Food", 38.00, "Local market"),
    ("2026-05-13", "Food", 52.00, "Restaurant weekend"),
    ("2026-05-15", "Food", 42.00, "Grocery restocking"),
    ("2026-05-17", "Food", 48.00, "Week supplies"),
    ("2026-05-18", "Food", 74.50, "Party supplies & catering"),
    
    # Transportation (under budget - $125)
    ("2026-05-02", "Transportation", 45.00, "Gas fill up"),
    ("2026-05-08", "Transportation", 40.00, "Uber/Lyft"),
    ("2026-05-14", "Transportation", 40.00, "Gas fill up"),
    
    # Entertainment (over budget - $165)
    ("2026-05-04", "Entertainment", 35.00, "Movie tickets"),
    ("2026-05-06", "Entertainment", 50.00, "PlayStation game"),
    ("2026-05-10", "Entertainment", 40.00, "Spotify subscription + concert"),
    ("2026-05-16", "Entertainment", 40.00, "Board games night"),
    
    # Shopping (way under budget - $85)
    ("2026-05-05", "Shopping", 45.00, "T-shirts"),
    ("2026-05-12", "Shopping", 40.00, "Socks & accessories"),
    
    # Utilities (near budget - $145)
    ("2026-05-01", "Utilities", 65.00, "Electric bill"),
    ("2026-05-01", "Utilities", 50.00, "Internet bill"),
    ("2026-05-15", "Utilities", 30.00, "Water bill"),
    
    # Healthcare (under budget - $75)
    ("2026-05-03", "Healthcare", 35.00, "Gym membership"),
    ("2026-05-10", "Healthcare", 40.00, "Pharmacy"),
]

category_totals = {}
for date, category, amount, description in expenses_data:
    try:
        storage.add_expense(amount, category, description, date)
        category_totals[category] = category_totals.get(category, 0) + amount
        print(f"  ✓ {date} | {category:<15} | ${amount:>7.2f} | {description}")
    except ValueError as e:
        print(f"  ✗ Error: {e}")

# ===== Summary =====
print("\n" + "="*70)
print("📊 SAMPLE DATA SUMMARY")
print("="*70)
print("\nBudget vs. Spending for May 2026:\n")

budgets = storage.list_budgets("2026-05")
for budget in budgets:
    cat_name = budget["category_name"]
    budget_limit = budget["monthly_limit"]
    spent = category_totals.get(cat_name, 0)
    remaining = budget_limit - spent
    pct = (spent / budget_limit * 100) if budget_limit > 0 else 0
    
    status = "✅" if pct <= 75 else "⚠️" if pct <= 100 else "❌"
    
    print(f"{status} {cat_name:<15} | Budget: ${budget_limit:>7.2f} | Spent: ${spent:>7.2f} | {pct:>5.1f}%")

total_budget = sum(b["monthly_limit"] for b in budgets)
total_spent = sum(category_totals.values())
total_pct = (total_spent / total_budget * 100) if total_budget > 0 else 0

print("-" * 70)
print(f"{'TOTAL':<15} | Budget: ${total_budget:>7.2f} | Spent: ${total_spent:>7.2f} | {total_pct:>5.1f}%")
print("="*70)

# Check alerts
print("\n🚨 BUDGET ALERTS:")
alerts = storage.get_alerts("2026-05")
if alerts:
    for alert in alerts:
        print(f"  • {alert['category_name']:<15} {alert['spent_pct']:>5.1f}% used - {alert['status'].upper()}")
else:
    print("  ✓ No alerts!")

print("\n✅ Sample data population complete!")
print("\n🚀 To view the app:")
print("   1. Run: python3 api.py")
print("   2. Open: http://localhost:8000")
