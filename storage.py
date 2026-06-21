import csv
import sqlite3
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple


@dataclass
class Expense:
    id: int
    amount: float
    category: str
    description: str
    date: str


@dataclass
class Category:
    id: int
    name: str
    description: str
    color_code: str
    is_active: bool


@dataclass
class Budget:
    id: int
    category_id: int
    monthly_limit: float
    year_month: str
    created_date: str
    updated_date: str


class ExpenseStorage:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    def init_db(self, force: bool = False) -> None:
        if force and self.db_path.exists():
            self.db_path.unlink()
        connection = sqlite3.connect(self.db_path)
        with connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS categories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    description TEXT,
                    color_code TEXT DEFAULT '#3498db',
                    is_active BOOLEAN DEFAULT 1
                )"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS expenses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    amount REAL NOT NULL,
                    category TEXT NOT NULL,
                    description TEXT,
                    date TEXT NOT NULL
                )"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS budgets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category_id INTEGER NOT NULL,
                    monthly_limit REAL NOT NULL,
                    year_month TEXT NOT NULL,
                    created_date TEXT NOT NULL,
                    updated_date TEXT NOT NULL,
                    UNIQUE(category_id, year_month),
                    FOREIGN KEY(category_id) REFERENCES categories(id)
                )"""
            )
        connection.close()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    def add_expense(self, amount: float, category: str, description: str, date: str) -> Expense:
        if amount <= 0:
            raise ValueError("Amount must be greater than zero.")
        try:
            parsed_date = datetime.strptime(date, "%Y-%m-%d")
        except ValueError as exc:
            raise ValueError("Date must use YYYY-MM-DD format.") from exc

        self.init_db()
        with self._connect() as conn:
            cursor = conn.execute(
                "INSERT INTO expenses (amount, category, description, date) VALUES (?, ?, ?, ?)",
                (amount, category.strip(), description.strip(), parsed_date.date().isoformat()),
            )
            expense_id = cursor.lastrowid

        return Expense(id=expense_id, amount=amount, category=category, description=description, date=parsed_date.date().isoformat())

    def list_expenses(self, limit: int = 50) -> List[Dict[str, str]]:
        self.init_db()
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, amount, category, description, date FROM expenses ORDER BY date DESC, id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def has_expenses(self) -> bool:
        self.init_db()
        with self._connect() as conn:
            row = conn.execute("SELECT 1 FROM expenses LIMIT 1").fetchone()
        return row is not None

    def get_summary(self) -> Dict[str, object]:
        self.init_db()
        with self._connect() as conn:
            total_row = conn.execute("SELECT COUNT(*) AS count, SUM(amount) AS total FROM expenses").fetchone()
            category_rows = conn.execute("SELECT category, SUM(amount) AS total FROM expenses GROUP BY category ORDER BY total DESC").fetchall()
            month_rows = conn.execute(
                "SELECT SUBSTR(date, 1, 7) AS month, SUM(amount) AS total FROM expenses GROUP BY month ORDER BY month DESC"
            ).fetchall()

        total = total_row["total"] or 0.0
        count = total_row["count"] or 0
        by_category = {row["category"]: row["total"] for row in category_rows}
        by_month = {row["month"]: row["total"] for row in month_rows}
        return {"total": total, "count": count, "by_category": by_category, "by_month": by_month}

    def get_recommendations(self, monthly_income: Optional[float] = None, savings_goal_pct: float = 20.0) -> List[str]:
        summary = self.get_summary()
        lines: List[str] = []
        total = summary["total"]
        by_category = summary["by_category"]

        if monthly_income is not None:
            goal = monthly_income * savings_goal_pct / 100.0
            saved = monthly_income - total
            lines.append(f"Your savings goal is {savings_goal_pct:.0f}% of income: ${goal:,.2f}")
            lines.append(f"Current spending: ${total:,.2f}")
            lines.append(f"Estimated savings: ${saved:,.2f}")
            if saved >= goal:
                lines.append("Good job! You are on track to meet or exceed your savings goal.")
            else:
                lines.append("You should reduce spending to meet your savings target.")

        if total == 0:
            lines.append("No expenses recorded yet.")
            return lines

        recommendations = self._category_recommendations(by_category, total)
        lines.extend(recommendations)
        lines.append("Try reviewing recurring costs and choosing lower-cost alternatives where possible.")
        return lines

    def _category_recommendations(self, by_category: Dict[str, float], total: float) -> List[str]:
        advice: List[str] = []
        if not by_category:
            return advice

        largest_categories = sorted(by_category.items(), key=lambda item: item[1], reverse=True)[:3]
        for category, amount in largest_categories:
            share = amount / total * 100
            if share >= 25:
                advice.append(f"{category}: This category accounts for {share:.0f}% of your spending. Look for major savings here.")
            elif share >= 15:
                advice.append(f"{category}: {share:.0f}% of spending is significant. Consider reducing non-essential purchases.")

        if "Food" in by_category and by_category["Food"] / total >= 0.15:
            advice.append("Food: Meal planning and cooking at home can help lower your food bill.")
        if "Entertainment" in by_category and by_category["Entertainment"] / total >= 0.1:
            advice.append("Entertainment: Try lowering subscription costs or choosing free activities.")
        if "Transportation" in by_category and by_category["Transportation"] / total >= 0.1:
            advice.append("Transportation: Carpooling, transit passes, or biking can reduce costs.")

        if not advice:
            advice.append("Your spending is balanced. Continue tracking expenses and adjust categories as needed.")

        return advice

    # ===== Category Management =====

    def add_category(self, name: str, description: str = "", color_code: str = "#3498db") -> Category:
        """Add a new spending category."""
        if not name or not name.strip():
            raise ValueError("Category name cannot be empty.")
        
        self.init_db()
        try:
            with self._connect() as conn:
                cursor = conn.execute(
                    "INSERT INTO categories (name, description, color_code, is_active) VALUES (?, ?, ?, ?)",
                    (name.strip(), description.strip(), color_code, True),
                )
                category_id = cursor.lastrowid
        except sqlite3.IntegrityError:
            raise ValueError(f"Category '{name}' already exists.")
        
        return Category(id=category_id, name=name, description=description, color_code=color_code, is_active=True)

    def list_categories(self, active_only: bool = True) -> List[Dict[str, object]]:
        """List all categories."""
        self.init_db()
        with self._connect() as conn:
            if active_only:
                rows = conn.execute("SELECT id, name, description, color_code, is_active FROM categories WHERE is_active = 1 ORDER BY name").fetchall()
            else:
                rows = conn.execute("SELECT id, name, description, color_code, is_active FROM categories ORDER BY name").fetchall()
        return [dict(row) for row in rows]

    def get_category_by_name(self, name: str) -> Optional[Dict[str, object]]:
        """Get a category by name."""
        self.init_db()
        with self._connect() as conn:
            row = conn.execute("SELECT id, name, description, color_code, is_active FROM categories WHERE name = ?", (name.strip(),)).fetchone()
        return dict(row) if row else None

    def update_category(self, category_id: int, name: str = None, description: str = None, color_code: str = None, is_active: bool = None) -> Category:
        """Update a category."""
        self.init_db()
        with self._connect() as conn:
            row = conn.execute("SELECT id, name, description, color_code, is_active FROM categories WHERE id = ?", (category_id,)).fetchone()
            if not row:
                raise ValueError(f"Category with id {category_id} not found.")
            
            current = dict(row)
            new_name = name if name is not None else current["name"]
            new_desc = description if description is not None else current["description"]
            new_color = color_code if color_code is not None else current["color_code"]
            new_active = is_active if is_active is not None else current["is_active"]
            
            conn.execute(
                "UPDATE categories SET name = ?, description = ?, color_code = ?, is_active = ? WHERE id = ?",
                (new_name, new_desc, new_color, new_active, category_id),
            )
        
        return Category(id=category_id, name=new_name, description=new_desc, color_code=new_color, is_active=new_active)

    def delete_category(self, category_id: int) -> None:
        """Soft-delete a category (mark as inactive)."""
        self.init_db()
        with self._connect() as conn:
            conn.execute("UPDATE categories SET is_active = 0 WHERE id = ?", (category_id,))

    # ===== Budget Management =====

    def add_budget(self, category_id: int, monthly_limit: float, year_month: str = None) -> Budget:
        """Add a budget for a category in a given month (YYYY-MM format)."""
        if monthly_limit <= 0:
            raise ValueError("Budget limit must be greater than zero.")
        
        if year_month is None:
            year_month = datetime.today().strftime("%Y-%m")
        
        self.init_db()
        try:
            with self._connect() as conn:
                cursor = conn.execute(
                    "INSERT INTO budgets (category_id, monthly_limit, year_month, created_date, updated_date) VALUES (?, ?, ?, ?, ?)",
                    (category_id, monthly_limit, year_month, datetime.today().isoformat(), datetime.today().isoformat()),
                )
                budget_id = cursor.lastrowid
        except sqlite3.IntegrityError:
            raise ValueError(f"Budget for category {category_id} in {year_month} already exists.")
        
        return Budget(id=budget_id, category_id=category_id, monthly_limit=monthly_limit, year_month=year_month, created_date=datetime.today().isoformat(), updated_date=datetime.today().isoformat())

    def list_budgets(self, year_month: str = None) -> List[Dict[str, object]]:
        """List all budgets for a given month."""
        if year_month is None:
            year_month = datetime.today().strftime("%Y-%m")
        
        self.init_db()
        with self._connect() as conn:
            rows = conn.execute(
                """SELECT b.id, b.category_id, c.name AS category_name, b.monthly_limit, b.year_month, b.created_date, b.updated_date
                   FROM budgets b
                   JOIN categories c ON b.category_id = c.id
                   WHERE b.year_month = ?
                   ORDER BY c.name""",
                (year_month,),
            ).fetchall()
        return [dict(row) for row in rows]

    def update_budget(self, budget_id: int, monthly_limit: float = None) -> Budget:
        """Update a budget limit."""
        self.init_db()
        with self._connect() as conn:
            row = conn.execute("SELECT id, category_id, monthly_limit, year_month FROM budgets WHERE id = ?", (budget_id,)).fetchone()
            if not row:
                raise ValueError(f"Budget with id {budget_id} not found.")
            
            current = dict(row)
            new_limit = monthly_limit if monthly_limit is not None else current["monthly_limit"]
            
            conn.execute(
                "UPDATE budgets SET monthly_limit = ?, updated_date = ? WHERE id = ?",
                (new_limit, datetime.today().isoformat(), budget_id),
            )
        
        return Budget(id=budget_id, category_id=current["category_id"], monthly_limit=new_limit, year_month=current["year_month"], created_date=current.get("created_date", ""), updated_date=datetime.today().isoformat())

    def delete_budget(self, budget_id: int) -> None:
        """Delete a budget."""
        self.init_db()
        with self._connect() as conn:
            conn.execute("DELETE FROM budgets WHERE id = ?", (budget_id,))

    def get_budget_by_category(self, category_id: int, year_month: str = None) -> Optional[Dict[str, object]]:
        """Get budget for a specific category in a month."""
        if year_month is None:
            year_month = datetime.today().strftime("%Y-%m")
        
        self.init_db()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, category_id, monthly_limit, year_month FROM budgets WHERE category_id = ? AND year_month = ?",
                (category_id, year_month),
            ).fetchone()
        return dict(row) if row else None

    # ===== Spending & Alert Analysis =====

    def get_category_spending(self, category: str, year_month: str = None) -> float:
        """Get total spending in a category for a given month."""
        if year_month is None:
            year_month = datetime.today().strftime("%Y-%m")
        
        self.init_db()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT SUM(amount) AS total FROM expenses WHERE category = ? AND SUBSTR(date, 1, 7) = ?",
                (category, year_month),
            ).fetchone()
        return row["total"] if row and row["total"] else 0.0

    def get_month_spending_by_category(self, year_month: str = None) -> Dict[str, float]:
        """Get spending by category for a given month."""
        if year_month is None:
            year_month = datetime.today().strftime("%Y-%m")
        
        self.init_db()
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT category, SUM(amount) AS total FROM expenses WHERE SUBSTR(date, 1, 7) = ? GROUP BY category",
                (year_month,),
            ).fetchall()
        return {row["category"]: row["total"] for row in rows}

    def get_alerts(self, year_month: str = None) -> List[Dict[str, object]]:
        """Get budget alerts (warnings and overages) for the current month."""
        if year_month is None:
            year_month = datetime.today().strftime("%Y-%m")
        
        budgets = self.list_budgets(year_month)
        spending = self.get_month_spending_by_category(year_month)
        alerts = []
        
        for budget in budgets:
            category_name = budget["category_name"]
            category_spending = spending.get(category_name, 0.0)
            budget_limit = budget["monthly_limit"]
            spent_pct = (category_spending / budget_limit * 100) if budget_limit > 0 else 0
            
            status = "on-track"
            if category_spending > budget_limit:
                status = "exceeded"
            elif spent_pct >= 90:
                status = "warning-critical"
            elif spent_pct >= 75:
                status = "warning"
            
            alerts.append({
                "budget_id": budget["id"],
                "category_name": category_name,
                "budget_limit": budget_limit,
                "spent": category_spending,
                "spent_pct": round(spent_pct, 1),
                "status": status,
            })
        
        return sorted(alerts, key=lambda a: a["spent_pct"], reverse=True)

    # ===== CSV Import/Export =====

    def export_to_csv(self, filepath: Path, year_month: str = None) -> None:
        """Export expenses for a month to CSV."""
        if year_month is None:
            year_month = datetime.today().strftime("%Y-%m")
        
        self.init_db()
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, date, category, amount, description FROM expenses WHERE SUBSTR(date, 1, 7) = ? ORDER BY date DESC",
                (year_month,),
            ).fetchall()
        
        with open(filepath, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["id", "date", "category", "amount", "description"])
            writer.writeheader()
            for row in rows:
                writer.writerow({
                    "id": row["id"],
                    "date": row["date"],
                    "category": row["category"],
                    "amount": row["amount"],
                    "description": row["description"],
                })

    def import_from_csv(self, filepath: Path) -> int:
        """Import expenses from CSV file. Returns count of imported expenses."""
        if not filepath.exists():
            raise ValueError(f"File {filepath} not found.")
        
        count = 0
        with open(filepath, "r") as f:
            reader = csv.DictReader(f)
            for row in reader:
                if not row.get("date") or not row.get("category") or not row.get("amount"):
                    continue
                try:
                    self.add_expense(
                        amount=float(row["amount"]),
                        category=row["category"],
                        description=row.get("description", ""),
                        date=row["date"],
                    )
                    count += 1
                except (ValueError, KeyError):
                    continue
        
        return count
