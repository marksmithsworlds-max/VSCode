from flask import Flask, render_template, jsonify, request, send_file
from pathlib import Path
from datetime import datetime
from storage import ExpenseStorage
import csv
import io

app = Flask(__name__, template_folder="templates", static_folder="static")
DB_PATH = Path("expenses.db")
storage = ExpenseStorage(DB_PATH)

# Initialize database on startup
storage.init_db()


# ===== Template Routes =====

@app.route("/")
def index():
    """Main dashboard page."""
    return render_template("index.html")


@app.route("/budgets")
def budgets_page():
    """Budget management page."""
    return render_template("budgets.html")


@app.route("/expenses")
def expenses_page():
    """Expenses list page."""
    return render_template("expenses.html")


@app.route("/categories")
def categories_page():
    """Category management page."""
    return render_template("categories.html")


@app.route("/import-export")
def import_export_page():
    """Import/export page."""
    return render_template("import_export.html")


# ===== API: Expenses =====

@app.route("/api/expenses", methods=["GET"])
def get_expenses():
    """Get all expenses or filtered by date range."""
    limit = request.args.get("limit", default=100, type=int)
    expenses = storage.list_expenses(limit=limit)
    return jsonify(expenses)


@app.route("/api/expenses", methods=["POST"])
def add_expense():
    """Add a new expense."""
    data = request.json
    try:
        expense = storage.add_expense(
            amount=float(data["amount"]),
            category=data["category"],
            description=data.get("description", ""),
            date=data.get("date", datetime.today().strftime("%Y-%m-%d")),
        )
        return jsonify({
            "id": expense.id,
            "amount": expense.amount,
            "category": expense.category,
            "description": expense.description,
            "date": expense.date,
        }), 201
    except (ValueError, KeyError) as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/expenses/<int:expense_id>", methods=["DELETE"])
def delete_expense(expense_id):
    """Delete an expense."""
    try:
        storage._connect().execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
        return jsonify({"success": True}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 400


# ===== API: Budgets =====

@app.route("/api/budgets", methods=["GET"])
def get_budgets():
    """Get budgets for the current or specified month."""
    year_month = request.args.get("year_month", default=datetime.today().strftime("%Y-%m"))
    budgets = storage.list_budgets(year_month)
    return jsonify(budgets)


@app.route("/api/budgets", methods=["POST"])
def add_budget():
    """Create a new budget."""
    data = request.json
    try:
        # First, ensure category exists
        category_name = data.get("category_name")
        category = storage.get_category_by_name(category_name)
        if not category:
            # Auto-create category if it doesn't exist
            cat = storage.add_category(category_name)
            category_id = cat.id
        else:
            category_id = category["id"]
        
        budget = storage.add_budget(
            category_id=category_id,
            monthly_limit=float(data["monthly_limit"]),
            year_month=data.get("year_month", datetime.today().strftime("%Y-%m")),
        )
        return jsonify({
            "id": budget.id,
            "category_id": budget.category_id,
            "monthly_limit": budget.monthly_limit,
            "year_month": budget.year_month,
        }), 201
    except (ValueError, KeyError) as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/budgets/<int:budget_id>", methods=["PUT"])
def update_budget(budget_id):
    """Update a budget."""
    data = request.json
    try:
        budget = storage.update_budget(
            budget_id=budget_id,
            monthly_limit=float(data.get("monthly_limit")),
        )
        return jsonify({
            "id": budget.id,
            "category_id": budget.category_id,
            "monthly_limit": budget.monthly_limit,
            "year_month": budget.year_month,
        }), 200
    except (ValueError, KeyError) as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/budgets/<int:budget_id>", methods=["DELETE"])
def delete_budget(budget_id):
    """Delete a budget."""
    try:
        storage.delete_budget(budget_id)
        return jsonify({"success": True}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 400


# ===== API: Categories =====

@app.route("/api/categories", methods=["GET"])
def get_categories():
    """Get all categories."""
    active_only = request.args.get("active_only", default=True, type=bool)
    categories = storage.list_categories(active_only=active_only)
    return jsonify(categories)


@app.route("/api/categories", methods=["POST"])
def add_category():
    """Add a new category."""
    data = request.json
    try:
        category = storage.add_category(
            name=data["name"],
            description=data.get("description", ""),
            color_code=data.get("color_code", "#3498db"),
        )
        return jsonify({
            "id": category.id,
            "name": category.name,
            "description": category.description,
            "color_code": category.color_code,
            "is_active": category.is_active,
        }), 201
    except (ValueError, KeyError) as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/categories/<int:category_id>", methods=["PUT"])
def update_category(category_id):
    """Update a category."""
    data = request.json
    try:
        category = storage.update_category(
            category_id=category_id,
            name=data.get("name"),
            description=data.get("description"),
            color_code=data.get("color_code"),
            is_active=data.get("is_active"),
        )
        return jsonify({
            "id": category.id,
            "name": category.name,
            "description": category.description,
            "color_code": category.color_code,
            "is_active": category.is_active,
        }), 200
    except (ValueError, KeyError) as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/categories/<int:category_id>", methods=["DELETE"])
def delete_category(category_id):
    """Delete a category."""
    try:
        storage.delete_category(category_id)
        return jsonify({"success": True}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 400


# ===== API: Dashboard Summary =====

@app.route("/api/dashboard", methods=["GET"])
def get_dashboard():
    """Get dashboard summary data."""
    year_month = request.args.get("year_month", default=datetime.today().strftime("%Y-%m"))
    
    budgets = storage.list_budgets(year_month)
    spending = storage.get_month_spending_by_category(year_month)
    alerts = storage.get_alerts(year_month)
    total_spending = sum(spending.values())
    
    return jsonify({
        "year_month": year_month,
        "total_spending": round(total_spending, 2),
        "budgets": budgets,
        "spending_by_category": spending,
        "alerts": alerts,
        "budget_count": len(budgets),
        "alert_count": sum(1 for a in alerts if a["status"] != "on-track"),
    })


# ===== API: Alerts =====

@app.route("/api/alerts", methods=["GET"])
def get_alerts():
    """Get current month budget alerts."""
    year_month = request.args.get("year_month", default=datetime.today().strftime("%Y-%m"))
    alerts = storage.get_alerts(year_month)
    return jsonify(alerts)


# ===== API: CSV Import/Export =====

@app.route("/api/export", methods=["GET"])
def export_csv():
    """Export expenses as CSV."""
    year_month = request.args.get("year_month", default=datetime.today().strftime("%Y-%m"))
    
    # Create CSV in memory
    output = io.StringIO()
    storage._connect()  # Ensure DB is initialized
    with storage._connect() as conn:
        rows = conn.execute(
            "SELECT id, date, category, amount, description FROM expenses WHERE SUBSTR(date, 1, 7) = ? ORDER BY date DESC",
            (year_month,),
        ).fetchall()
    
    writer = csv.writer(output)
    writer.writerow(["id", "date", "category", "amount", "description"])
    for row in rows:
        writer.writerow([row["id"], row["date"], row["category"], row["amount"], row["description"]])
    
    output.seek(0)
    return send_file(
        io.BytesIO(output.getvalue().encode("utf-8")),
        mimetype="text/csv",
        as_attachment=True,
        download_name=f"expenses_{year_month}.csv",
    )


@app.route("/api/import", methods=["POST"])
def import_csv():
    """Import expenses from CSV file."""
    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400
    
    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400
    
    try:
        # Read CSV from uploaded file
        stream = io.TextIOWrapper(file.stream, encoding="utf-8")
        reader = csv.DictReader(stream)
        count = 0
        
        for row in reader:
            if not row.get("date") or not row.get("category") or not row.get("amount"):
                continue
            try:
                storage.add_expense(
                    amount=float(row["amount"]),
                    category=row["category"],
                    description=row.get("description", ""),
                    date=row["date"],
                )
                count += 1
            except (ValueError, KeyError):
                continue
        
        return jsonify({"imported": count}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 400


if __name__ == "__main__":
    app.run(debug=True, port=8000)
