"""Student Expense Manager - Flask application factory."""
import csv
import io
import os

from flask import (Flask, flash, jsonify, redirect, render_template, request,
                   url_for)

from . import db, models


def create_app(config=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-secret-change-me"),
        DATABASE_URL=os.environ.get("DATABASE_URL", "sqlite:///expenses.db"),
    )
    if config:
        app.config.update(config)

    db.init_app(app)

    pages = {"home": "Dashboard", "expenses": "Expenses", "analytics": "Analytics",
             "goals": "Goals & bills", "quests": "Quests"}

    @app.route("/", defaults={"page": "home"})
    @app.route("/<any(expenses,analytics,goals,quests):page>")
    def index(page):
        if page == "home" and request.args.keys() & {"search", "category", "payment_method", "date_from", "date_to", "pinned"}:
            page = "expenses"
        selected = request.args.get("category", "")
        search = request.args.get("search", "").strip()
        date_from = request.args.get("date_from", "").strip()
        date_to = request.args.get("date_to", "").strip()
        selected_payment = request.args.get("payment_method", "").strip()
        pinned_only = request.args.get("pinned") == "1"
        return render_template(
            "index.html", page=page, pages=pages,
            expenses=models.list_expenses(
                selected or None,
                search or None,
                date_from or None,
                date_to or None,
                selected_payment or None,
                pinned_only,
            ) if page == "expenses" else [],
            summary=models.get_summary(),
            categories=models.CATEGORIES,
            payment_methods=models.PAYMENT_METHODS,
            selected=selected,
            selected_payment=selected_payment,
            pinned_only=pinned_only,
            search=search,
            date_from=date_from,
            date_to=date_to,
            today=models.date.today().isoformat(),
            month_label=models.date.today().strftime("%B %Y"),
        )

    @app.route("/add", methods=["POST"])
    def add():
        data, errors = models.validate_expense(request.form)
        if errors:
            for message in errors:
                flash(message, "error")
        else:
            models.add_expense(data)
            flash("Expense added.", "success")
        return redirect(url_for("index", page="expenses") if request.form.get("return_page") == "expenses" else url_for("index"))

    @app.route("/edit/<int:expense_id>", methods=["POST"])
    def edit(expense_id):
        data, errors = models.validate_expense(request.form)
        if errors:
            for message in errors:
                flash(message, "error")
        elif models.update_expense(expense_id, data):
            flash("Expense updated.", "success")
        else:
            flash("Expense not found.", "error")
        return redirect(url_for("index", page="expenses"))

    @app.route("/delete/<int:expense_id>", methods=["POST"])
    def delete(expense_id):
        if models.delete_expense(expense_id):
            flash("Expense deleted.", "success")
        else:
            flash("Expense not found.", "error")
        return redirect(url_for("index", page="expenses"))

    @app.route("/delete-bulk", methods=["POST"])
    def delete_bulk():
        ids = request.form.getlist("expense_ids")
        removed = models.delete_expenses(ids)
        if removed:
            flash(f"Deleted {removed} expense(s).", "success")
        else:
            flash("No expenses selected.", "error")
        return redirect(url_for("index", page="expenses"))

    @app.route("/import", methods=["POST"])
    def import_csv():
        uploaded = request.files.get("file")
        if not uploaded or not uploaded.filename:
            flash("Please choose a CSV file to import.", "error")
            return redirect(url_for("index", page="expenses"))
        try:
            text = uploaded.read().decode("utf-8-sig")
        except UnicodeDecodeError:
            flash("CSV file must be UTF-8 encoded.", "error")
            return redirect(url_for("index", page="expenses"))

        reader = csv.DictReader(io.StringIO(text))
        added = 0
        skipped = 0
        for row in reader:
            if None in row:
                skipped += 1
                continue
            norm = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
            form_data = {
                "title": norm.get("title", ""),
                "amount": norm.get("amount", ""),
                "category": norm.get("category", "Other") or "Other",
                "spent_on": norm.get("date") or norm.get("spent_on") or "",
                "payment_method": norm.get("payment_method", "UPI"),
                "note": norm.get("note", ""),
            }
            data, errors = models.validate_expense(form_data)
            if errors:
                skipped += 1
            else:
                models.add_expense(data)
                added += 1

        if added:
            msg = f"Imported {added} expense(s)."
            if skipped:
                msg += f" Skipped {skipped} invalid row(s)."
            flash(msg, "success")
        else:
            flash("No valid expenses found in CSV.", "error")
        return redirect(url_for("index", page="expenses"))

    @app.route("/toggle-pin/<int:expense_id>", methods=["POST"])
    def toggle_pin(expense_id):
        state = models.toggle_pin(expense_id)
        if state is None:
            flash("Expense not found.", "error")
        else:
            flash("Expense pinned." if state else "Expense unpinned.", "success")
        return redirect(url_for("index", page="expenses"))

    @app.route("/clear-all", methods=["POST"])
    def clear_all():
        removed = models.clear_all_expenses()
        flash(f"Cleared {removed} expense(s)." if removed else "Nothing to clear.", "success" if removed else "error")
        return redirect(url_for("index", page="expenses"))

    @app.route("/seed-demo", methods=["POST"])
    def seed_demo():
        added = models.seed_mock_data()
        flash(f"Loaded {added} mock expenses.", "success")
        return redirect(url_for("index", page="expenses"))

    @app.route("/api/expenses", methods=["GET", "POST"])
    def api_expenses():
        if request.method == "POST":
            payload = request.get_json(silent=True) or request.form
            data, errors = models.validate_expense(payload)
            if errors:
                return jsonify(errors=errors), 400
            expense_id = models.add_expense(data)
            created = models.get_expense(expense_id)
            return jsonify(created), 201
        category = request.args.get("category") or None
        search = (request.args.get("search") or "").strip() or None
        date_from = (request.args.get("date_from") or "").strip() or None
        date_to = (request.args.get("date_to") or "").strip() or None
        payment_method = (request.args.get("payment_method") or "").strip() or None
        pinned_only = request.args.get("pinned") == "1"
        return jsonify(models.list_expenses(category, search, date_from, date_to, payment_method, pinned_only))

    @app.route("/api/expenses/<int:expense_id>", methods=["GET", "PUT", "DELETE"])
    def api_expense_detail(expense_id):
        if request.method == "DELETE":
            if models.delete_expense(expense_id):
                return jsonify(status="deleted"), 200
            return jsonify(error="Expense not found."), 404
        if request.method == "PUT":
            payload = request.get_json(silent=True) or request.form
            data, errors = models.validate_expense(payload)
            if errors:
                return jsonify(errors=errors), 400
            if models.update_expense(expense_id, data):
                return jsonify(models.get_expense(expense_id)), 200
            return jsonify(error="Expense not found."), 404
        expense = models.get_expense(expense_id)
        if expense is None:
            return jsonify(error="Expense not found."), 404
        return jsonify(expense)

    @app.route("/api/summary")
    def api_summary():
        return jsonify(models.get_summary())

    @app.route("/api/categories")
    def api_categories():
        return jsonify(models.CATEGORIES)

    @app.route("/health")
    def health():
        """Used by Docker HEALTHCHECK and monitoring."""
        try:
            db.get_db().query("SELECT 1 AS ok")
            return jsonify(status="ok"), 200
        except Exception:  # pragma: no cover
            app.logger.exception("Database health check failed")
            return jsonify(status="error"), 503

    return app
