"""Business logic for expenses (kept separate from the web routes)."""
import math
from datetime import date, datetime, timedelta

from .db import get_db

MAX_TITLE_LENGTH = 100
MAX_NOTE_LENGTH = 200

CATEGORIES = [
    "Food",
    "Transport",
    "Books & Supplies",
    "Rent & Utilities",
    "Entertainment",
    "Health",
    "Other",
]

PAYMENT_METHODS = ["UPI", "Cash", "Card", "NetBanking"]


def validate_expense(form):
    """Return (clean_data, errors) for a submitted expense form."""
    if not hasattr(form, "get") or any(
        not isinstance(form.get(k, ""), str) or "\x00" in form.get(k, "")
        for k in ("title", "category", "note", "spent_on", "payment_method")
    ) or isinstance(form.get("amount"), bool):
        return {}, ["Invalid expense fields."]
    errors = []
    title = (form.get("title") or "").strip()
    category = (form.get("category") or "").strip()
    note = (form.get("note") or "").strip()
    spent_on = (form.get("spent_on") or "").strip() or date.today().isoformat()
    payment_method = (form.get("payment_method") or "UPI").strip() or "UPI"

    if not title:
        errors.append("Title is required.")
    elif len(title) > MAX_TITLE_LENGTH:
        errors.append(f"Title must be at most {MAX_TITLE_LENGTH} characters.")
    if len(note) > MAX_NOTE_LENGTH:
        errors.append(f"Note must be at most {MAX_NOTE_LENGTH} characters.")
    if category not in CATEGORIES:
        errors.append("Please choose a valid category.")
    if payment_method not in PAYMENT_METHODS:
        errors.append("Please choose a valid payment method.")

    amount = None
    try:
        parsed = float(form.get("amount", ""))
        if not math.isfinite(parsed):
            errors.append("Amount must be a finite number.")
        elif parsed > 99999999.99:
            errors.append("Amount exceeds 99,999,999.99.")
        else:
            amount = round(parsed, 2)
            if amount <= 0:
                errors.append("Amount must be greater than zero.")
    except (TypeError, ValueError, OverflowError):
        errors.append("Amount must be a number.")

    try:
        spent_on = datetime.strptime(spent_on, "%Y-%m-%d").date().isoformat()
    except ValueError:
        errors.append("Date must be in YYYY-MM-DD format.")

    data = {
        "title": title,
        "amount": amount,
        "category": category,
        "spent_on": spent_on,
        "note": note,
        "payment_method": payment_method,
    }
    return data, errors


def add_expense(data):
    return get_db().insert_id(
        "INSERT INTO expenses (title, amount, category, spent_on, note, payment_method) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (
            data["title"],
            data["amount"],
            data["category"],
            data["spent_on"],
            data["note"],
            data.get("payment_method", "UPI"),
        ),
    )


def list_expenses(category=None, search=None, date_from=None, date_to=None, payment_method=None, pinned_only=False):
    """List expenses, optionally filtered by category, keyword, date range, payment method, and pin state."""
    clauses = []
    params = []
    if category:
        clauses.append("category = ?")
        params.append(category)
    term = search.strip().lower() if search else ""
    if term:
        pattern = f"%{term}%"
        clauses.append("(LOWER(title) LIKE ? OR LOWER(note) LIKE ?)")
        params.extend([pattern, pattern])
    if date_from:
        clauses.append("spent_on >= ?")
        params.append(date_from)
    if date_to:
        clauses.append("spent_on <= ?")
        params.append(date_to)
    if payment_method:
        clauses.append("payment_method = ?")
        params.append(payment_method)
    if pinned_only:
        clauses.append("is_pinned = 1")
    sql = "SELECT * FROM expenses"
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY is_pinned DESC, spent_on DESC, id DESC"
    return get_db().query(sql, tuple(params))


def get_expense(expense_id):
    """Return a single expense dict by ID, or None if not found."""
    rows = get_db().query("SELECT * FROM expenses WHERE id = ?", (expense_id,))
    return rows[0] if rows else None


def update_expense(expense_id, data):
    """Update an existing expense by ID and return True if a row was updated."""
    return (
        get_db().execute(
            "UPDATE expenses SET title = ?, amount = ?, category = ?, spent_on = ?, note = ?, payment_method = ? "
            "WHERE id = ?",
            (
                data["title"],
                data["amount"],
                data["category"],
                data["spent_on"],
                data["note"],
                data.get("payment_method", "UPI"),
                expense_id,
            ),
        )
        > 0
    )


def toggle_pin(expense_id):
    """Toggle is_pinned on an expense and return the new pin state, or None if not found."""
    row = get_expense(expense_id)
    if not row:
        return None
    new_state = 0 if row.get("is_pinned") else 1
    get_db().execute("UPDATE expenses SET is_pinned = ? WHERE id = ?", (new_state, expense_id))
    return bool(new_state)


def clear_all_expenses():
    """Delete all expenses and return the number of rows removed."""
    return get_db().execute("DELETE FROM expenses")


def seed_mock_data():
    """Insert realistic multi-month student mock expenses and return the count added."""
    today = date.today()

    def ago(days):
        return (today - timedelta(days=days)).isoformat()

    mock_rows = [
        {"title": "Canteen Lunch", "amount": 70.00, "category": "Food", "spent_on": ago(0), "note": "Thali & curd", "payment_method": "UPI", "is_pinned": 0},
        {"title": "Chai & Samosa", "amount": 30.00, "category": "Food", "spent_on": ago(0), "note": "Evening break", "payment_method": "Cash", "is_pinned": 0},
        {"title": "Bus Fare", "amount": 40.00, "category": "Transport", "spent_on": ago(1), "note": "College commute", "payment_method": "UPI", "is_pinned": 0},
        {"title": "Photocopy & Notes", "amount": 65.00, "category": "Books & Supplies", "spent_on": ago(2), "note": "Unit 3 printouts", "payment_method": "Cash", "is_pinned": 0},
        {"title": "Maggi & Coffee", "amount": 55.00, "category": "Food", "spent_on": ago(3), "note": "Late night study", "payment_method": "UPI", "is_pinned": 0},
        {"title": "Medical Store", "amount": 120.00, "category": "Health", "spent_on": ago(4), "note": "Tablets & balm", "payment_method": "UPI", "is_pinned": 0},
        {"title": "Movie Ticket", "amount": 180.00, "category": "Entertainment", "spent_on": ago(5), "note": "Weekend matinee", "payment_method": "UPI", "is_pinned": 0},
        {"title": "Laundry & Ironing", "amount": 90.00, "category": "Other", "spent_on": ago(6), "note": "Weekly clothes", "payment_method": "Cash", "is_pinned": 0},
        {"title": "Notebooks & Pens", "amount": 160.00, "category": "Books & Supplies", "spent_on": ago(9), "note": "Stationery shop", "payment_method": "Cash", "is_pinned": 0},
        {"title": "Auto Rickshaw", "amount": 60.00, "category": "Transport", "spent_on": ago(14), "note": "Shared auto", "payment_method": "Cash", "is_pinned": 0},
        {"title": "Mobile Recharge", "amount": 249.00, "category": "Rent & Utilities", "spent_on": ago(21), "note": "28-day data pack", "payment_method": "UPI", "is_pinned": 1},
        {"title": "Room Electricity Share", "amount": 450.00, "category": "Rent & Utilities", "spent_on": ago(33), "note": "Split with roommate", "payment_method": "NetBanking", "is_pinned": 1},
        {"title": "Haircut", "amount": 100.00, "category": "Other", "spent_on": ago(38), "note": "Local salon", "payment_method": "Cash", "is_pinned": 0},
        {"title": "Pizza Split", "amount": 190.00, "category": "Food", "spent_on": ago(46), "note": "Split 4 ways", "payment_method": "UPI", "is_pinned": 0},
        {"title": "Monthly Bus Pass", "amount": 350.00, "category": "Transport", "spent_on": ago(64), "note": "Student pass renewal", "payment_method": "Card", "is_pinned": 1},
    ]

    db = get_db()
    for row in mock_rows:
        db.execute(
            "INSERT INTO expenses (title, amount, category, spent_on, note, payment_method, is_pinned) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                row["title"],
                row["amount"],
                row["category"],
                row["spent_on"],
                row["note"],
                row["payment_method"],
                row["is_pinned"],
            ),
        )
    return len(mock_rows)
def delete_expense(expense_id):
    """Delete an expense by ID and return True if a row was removed."""
    return get_db().execute("DELETE FROM expenses WHERE id = ?", (expense_id,)) > 0


def delete_expenses(expense_ids):
    """Delete multiple expenses by ID and return the number of rows removed."""
    clean_ids = [int(i) for i in expense_ids if str(i).isdigit()]
    if not clean_ids:
        return 0
    placeholders = ", ".join("?" for _ in clean_ids)
    return get_db().execute(
        f"DELETE FROM expenses WHERE id IN ({placeholders})", tuple(clean_ids)
    )


def get_summary():
    """Totals shown on the dashboard cards and category chart."""
    db = get_db()
    first = date.today().replace(day=1)
    previous = (first - timedelta(days=1)).replace(day=1)
    month_prefix = first.strftime("%Y-%m") + "%"
    last_month = db.query(
        "SELECT COALESCE(SUM(amount), 0) AS t FROM expenses WHERE spent_on >= ? AND spent_on < ?",
        (previous.isoformat(), first.isoformat()),
    )[0]["t"]
    total = db.query(
        "SELECT COALESCE(SUM(amount), 0) AS t, COUNT(*) AS c, "
        "COALESCE(AVG(amount), 0) AS avg_amt, COALESCE(MAX(amount), 0) AS max_amt "
        "FROM expenses"
    )[0]
    month = db.query(
        "SELECT COALESCE(SUM(amount), 0) AS t FROM expenses WHERE spent_on LIKE ?",
        (month_prefix,),
    )[0]
    housing = db.query(
        "SELECT COALESCE(SUM(amount), 0) AS paid FROM expenses "
        "WHERE spent_on LIKE ? AND category = ?",
        (month_prefix, "Rent & Utilities"),
    )[0]["paid"]
    by_category = db.query(
        "SELECT category, SUM(amount) AS total FROM expenses "
        "GROUP BY category ORDER BY total DESC"
    )
    monthly_rows = db.query(
        "SELECT SUBSTR(spent_on, 1, 7) AS month, SUM(amount) AS total "
        "FROM expenses GROUP BY SUBSTR(spent_on, 1, 7) "
        "ORDER BY month DESC LIMIT 6"
    )
    monthly_rows.reverse()
    max_month = max((float(r["total"]) for r in monthly_rows), default=0.0)
    for row in monthly_rows:
        row["total"] = round(float(row["total"]), 2)
        row["percent"] = round(row["total"] / max_month * 100) if max_month else 0

    today_str = date.today().isoformat()
    today_row = db.query(
        "SELECT COALESCE(SUM(amount), 0) AS t FROM expenses WHERE spent_on = ?",
        (today_str,),
    )[0]

    by_payment = db.query(
        "SELECT COALESCE(payment_method, 'UPI') AS method, SUM(amount) AS total, COUNT(*) AS count "
        "FROM expenses GROUP BY COALESCE(payment_method, 'UPI') ORDER BY total DESC"
    )
    for row in by_payment:
        row["total"] = round(float(row["total"]), 2)

    start_7 = (date.today() - timedelta(days=6)).isoformat()
    daily_raw = {
        r["spent_on"]: float(r["total"])
        for r in db.query(
            "SELECT spent_on, SUM(amount) AS total FROM expenses "
            "WHERE spent_on >= ? GROUP BY spent_on",
            (start_7,),
        )
    }
    daily_trend = []
    for offset in range(6, -1, -1):
        d = date.today() - timedelta(days=offset)
        ds = d.isoformat()
        daily_trend.append({
            "date": ds,
            "label": d.strftime("%a"),
            "total": round(daily_raw.get(ds, 0.0), 2),
        })
    max_day = max((r["total"] for r in daily_trend), default=0.0)
    for r in daily_trend:
        r["percent"] = round(r["total"] / max_day * 100) if max_day else 0

    grand = float(total["t"])
    for row in by_category:
        row["total"] = float(row["total"])
        row["percent"] = round(row["total"] / grand * 100) if grand else 0
    return {
        "total": round(grand, 2),
        "count": int(total["c"]),
        "average": round(float(total["avg_amt"]), 2),
        "highest": round(float(total["max_amt"]), 2),
        "today_total": round(float(today_row["t"]), 2),
        "housing_paid": round(float(housing), 2),
        "previous_month": round(float(last_month), 2),
        "this_month": round(float(month["t"]), 2),
        "top_category": by_category[0]["category"] if by_category else "-",
        "by_category": by_category,
        "by_payment": by_payment,
        "monthly_trend": monthly_rows,
        "daily_trend": daily_trend,
    }
