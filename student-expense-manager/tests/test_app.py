"""Automated unit tests (run with: pytest  OR  python -m unittest)."""
import io
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from app import create_app, models  # noqa: E402


class ExpenseAppTests(unittest.TestCase):
    def setUp(self):
        self.db_file = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.db_file.close()
        self.app = create_app(
            {"TESTING": True, "DATABASE_URL": f"sqlite:///{self.db_file.name}"}
        )
        self.client = self.app.test_client()

    def tearDown(self):
        os.unlink(self.db_file.name)

    def add(self, **overrides):
        form = {"title": "Lunch", "amount": "120.50", "category": "Food",
                "spent_on": "2026-01-15", "note": ""}
        form.update(overrides)
        return self.client.post("/add", data=form, follow_redirects=True)

    # --- tests ---------------------------------------------------------
    def test_health_endpoint_returns_ok(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["status"], "ok")

    def test_add_expense_appears_in_list(self):
        response = self.add()
        self.assertIn(b"Expense added.", response.data)
        items = self.client.get("/api/expenses").get_json()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["title"], "Lunch")
        self.assertAlmostEqual(items[0]["amount"], 120.50)

    def test_negative_amount_is_rejected(self):
        response = self.add(amount="-5")
        self.assertIn(b"Amount must be greater than zero.", response.data)
        self.assertEqual(self.client.get("/api/expenses").get_json(), [])

    def test_missing_title_is_rejected(self):
        response = self.add(title="  ")
        self.assertIn(b"Title is required.", response.data)

    def test_delete_expense(self):
        self.add()
        expense_id = self.client.get("/api/expenses").get_json()[0]["id"]
        self.client.post(f"/delete/{expense_id}", follow_redirects=True)
        self.assertEqual(self.client.get("/api/expenses").get_json(), [])

    def test_filter_by_category(self):
        self.add(title="Bus pass", category="Transport", amount="300")
        self.add(title="Pizza", category="Food", amount="250")
        food = self.client.get("/api/expenses?category=Food").get_json()
        self.assertEqual([e["title"] for e in food], ["Pizza"])

    def test_summary_totals(self):
        self.add(amount="100", category="Food")
        self.add(amount="50", category="Transport")
        with self.app.app_context():
            summary = models.get_summary()
        self.assertEqual(summary["total"], 150.0)
        self.assertEqual(summary["count"], 2)
        self.assertEqual(summary["top_category"], "Food")

    def test_validate_expense_accepts_good_data(self):
        data, errors = models.validate_expense(
            {"title": "Notebook", "amount": "45", "category": "Books & Supplies",
             "spent_on": "2026-02-01"})
        self.assertEqual(errors, [])
        self.assertEqual(data["amount"], 45.0)

    def test_invalid_date_is_rejected(self):
        response = self.add(spent_on="15-01-2026")
        self.assertIn(b"Date must be in YYYY-MM-DD format.", response.data)

    def test_non_finite_amount_is_rejected(self):
        for bad in ("nan", "inf", "-inf"):
            response = self.add(amount=bad)
            self.assertIn(b"Amount must be a finite number.", response.data)
        self.assertEqual(self.client.get("/api/expenses").get_json(), [])

    def test_overlong_title_is_rejected(self):
        response = self.add(title="x" * (models.MAX_TITLE_LENGTH + 1))
        self.assertIn(b"Title must be at most 100 characters.", response.data)

    def test_delete_missing_expense_shows_error(self):
        response = self.client.post("/delete/9999", follow_redirects=True)
        self.assertIn(b"Expense not found.", response.data)

    def test_search_expenses_matches_title_and_note(self):
        self.add(title="Metro ticket", note="To campus", category="Transport", amount="40")
        self.add(title="Sandwich", note="Morning bite", category="Food", amount="80")
        by_title = self.client.get("/api/expenses?search=metro").get_json()
        by_note = self.client.get("/api/expenses?search=morning").get_json()
        self.assertEqual([e["title"] for e in by_title], ["Metro ticket"])
        self.assertEqual([e["title"] for e in by_note], ["Sandwich"])

    def test_api_summary_and_single_expense(self):
        self.add(title="Coffee", amount="60", category="Food")
        expense_id = self.client.get("/api/expenses").get_json()[0]["id"]
        detail = self.client.get(f"/api/expenses/{expense_id}")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.get_json()["title"], "Coffee")
        self.assertEqual(self.client.get("/api/expenses/9999").status_code, 404)
        summary = self.client.get("/api/summary").get_json()
        self.assertEqual(summary["total"], 60.0)
        self.assertEqual(summary["count"], 1)

    def test_edit_expense_updates_fields(self):
        self.add(title="Tea", amount="20", category="Food", spent_on="2026-01-10")
        expense_id = self.client.get("/api/expenses").get_json()[0]["id"]
        resp = self.client.post(
            f"/edit/{expense_id}",
            data={
                "title": "Green Tea",
                "amount": "35.50",
                "category": "Health",
                "spent_on": "2026-01-11",
                "note": "Updated note",
            },
            follow_redirects=True,
        )
        self.assertIn(b"Expense updated.", resp.data)
        updated = self.client.get(f"/api/expenses/{expense_id}").get_json()
        self.assertEqual(updated["title"], "Green Tea")
        self.assertAlmostEqual(updated["amount"], 35.50)
        self.assertEqual(updated["category"], "Health")
        self.assertEqual(updated["note"], "Updated note")

    def test_edit_missing_expense_shows_error(self):
        resp = self.client.post(
            "/edit/9999",
            data={"title": "Ghost", "amount": "10", "category": "Other", "spent_on": "2026-01-01"},
            follow_redirects=True,
        )
        self.assertIn(b"Expense not found.", resp.data)

    def test_filter_by_date_range(self):
        self.add(title="Jan item", spent_on="2026-01-10", amount="50")
        self.add(title="Feb item", spent_on="2026-02-15", amount="75")
        self.add(title="Mar item", spent_on="2026-03-20", amount="100")
        items = self.client.get("/api/expenses?date_from=2026-02-01&date_to=2026-02-28").get_json()
        self.assertEqual([e["title"] for e in items], ["Feb item"])

    def test_bulk_delete_expenses(self):
        self.add(title="One", amount="10")
        self.add(title="Two", amount="20")
        self.add(title="Three", amount="30")
        ids = [e["id"] for e in self.client.get("/api/expenses").get_json()]
        resp = self.client.post(
            "/delete-bulk",
            data={"expense_ids": [str(ids[0]), str(ids[1])]},
            follow_redirects=True,
        )
        self.assertIn(b"Deleted 2 expense(s).", resp.data)
        remaining = self.client.get("/api/expenses").get_json()
        self.assertEqual(len(remaining), 1)

    def test_bulk_delete_empty_shows_error(self):
        resp = self.client.post("/delete-bulk", data={}, follow_redirects=True)
        self.assertIn(b"No expenses selected.", resp.data)

    def test_summary_includes_average_and_highest(self):
        self.add(title="Small", amount="40", category="Food")
        self.add(title="Large", amount="100", category="Transport")
        summary = self.client.get("/api/summary").get_json()
        self.assertAlmostEqual(summary["average"], 70.0)
        self.assertAlmostEqual(summary["highest"], 100.0)

    def test_import_csv_adds_valid_rows_and_skips_invalid(self):
        csv_body = (
            "Date,Title,Category,Amount,Note\n"
            "2026-01-20,Notebook,Books & Supplies,120.00,Class notes\n"
            "2026-01-21,Bad Row,Food,-15,Invalid negative\n"
        )
        resp = self.client.post(
            "/import",
            data={"file": (io.BytesIO(csv_body.encode("utf-8")), "expenses.csv")},
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        self.assertIn(b"Imported 1 expense(s). Skipped 1 invalid row(s).", resp.data)
        items = self.client.get("/api/expenses").get_json()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["title"], "Notebook")

    def test_payment_method_and_filter(self):
        self.add(title="Coffee", amount="50", payment_method="Cash")
        self.add(title="Cab", amount="180", payment_method="UPI")
        cash_items = self.client.get("/api/expenses?payment_method=Cash").get_json()
        self.assertEqual([e["title"] for e in cash_items], ["Coffee"])

    def test_toggle_pin_and_pinned_filter(self):
        self.add(title="Normal", amount="30")
        self.add(title="Tuition", amount="5000")
        items = self.client.get("/api/expenses").get_json()
        tuition_id = next(e["id"] for e in items if e["title"] == "Tuition")
        resp = self.client.post(f"/toggle-pin/{tuition_id}", follow_redirects=True)
        self.assertIn(b"Expense pinned.", resp.data)
        pinned = self.client.get("/api/expenses?pinned=1").get_json()
        self.assertEqual([e["title"] for e in pinned], ["Tuition"])

    def test_rest_api_crud_and_clear_all(self):
        create = self.client.post(
            "/api/expenses",
            json={"title": "API Snack", "amount": 90, "category": "Food", "payment_method": "Card"},
        )
        self.assertEqual(create.status_code, 201)
        item_id = self.client.get("/api/expenses").get_json()[0]["id"]

        upd = self.client.put(
            f"/api/expenses/{item_id}",
            json={"title": "API Dinner", "amount": 150, "category": "Food", "payment_method": "UPI"},
        )
        self.assertEqual(upd.status_code, 200)
        self.assertEqual(upd.get_json()["title"], "API Dinner")

        summary = self.client.get("/api/summary").get_json()
        self.assertEqual(len(summary["daily_trend"]), 7)
        self.assertTrue(any(p["method"] == "UPI" for p in summary["by_payment"]))

        clear = self.client.post("/clear-all", follow_redirects=True)
        self.assertIn(b"Cleared 1 expense(s).", clear.data)
        self.assertEqual(self.client.get("/api/expenses").get_json(), [])


    def test_update_expense_model(self):
        self.add(title="Old Lunch", amount="100")
        expense_id = self.client.get("/api/expenses").get_json()[0]["id"]
        with self.app.app_context():
            updated = models.update_expense(
                expense_id,
                {
                    "title": "New Lunch",
                    "amount": 150.0,
                    "category": "Food",
                    "spent_on": "2026-01-16",
                    "note": "Updated",
                },
            )
            self.assertTrue(updated)
            row = models.get_expense(expense_id)
            self.assertEqual(row["title"], "New Lunch")
            self.assertAlmostEqual(row["amount"], 150.0)
            self.assertFalse(models.update_expense(9999, row))


    def test_api_update_expense(self):
        self.add(title="Coffee", amount="40")
        expense_id = self.client.get("/api/expenses").get_json()[0]["id"]
        resp = self.client.put(
            f"/api/expenses/{expense_id}",
            json={"title": "Espresso", "amount": "60", "category": "Food",
                  "spent_on": "2026-01-16", "note": "Double"},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["title"], "Espresso")
        bad = self.client.put(f"/api/expenses/{expense_id}", json={"title": "", "amount": "-1"})
        self.assertEqual(bad.status_code, 400)
        missing = self.client.put("/api/expenses/9999", json={"title": "X", "amount": "10", "category": "Food"})
        self.assertEqual(missing.status_code, 404)


    def test_api_delete_expense(self):
        self.add(title="Snack", amount="25")
        expense_id = self.client.get("/api/expenses").get_json()[0]["id"]
        resp = self.client.delete(f"/api/expenses/{expense_id}")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["status"], "deleted")
        missing = self.client.delete(f"/api/expenses/{expense_id}")
        self.assertEqual(missing.status_code, 404)


    def test_api_create_expense(self):
        resp = self.client.post(
            "/api/expenses",
            json={"title": "Book", "amount": "220", "category": "Books & Supplies",
                  "spent_on": "2026-02-10", "note": "Python"},
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.get_json()["title"], "Book")
        bad = self.client.post("/api/expenses", json={"title": "", "amount": "0"})
        self.assertEqual(bad.status_code, 400)


    def test_api_categories(self):
        resp = self.client.get("/api/categories")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Food", resp.get_json())


    def test_list_expenses_date_range(self):
        self.add(title="Jan", spent_on="2026-01-10")
        self.add(title="Feb", spent_on="2026-02-15")
        self.add(title="Mar", spent_on="2026-03-20")
        with self.app.app_context():
            items = models.list_expenses(date_from="2026-02-01", date_to="2026-02-28")
        self.assertEqual([e["title"] for e in items], ["Feb"])

    def test_seed_demo_populates_mock_data(self):
        resp = self.client.post("/seed-demo", follow_redirects=True)
        self.assertIn(b"Loaded 15 mock expenses.", resp.data)
        items = self.client.get("/api/expenses").get_json()
        self.assertEqual(len(items), 15)
        summary = self.client.get("/api/summary").get_json()
        self.assertGreater(summary["total"], 0)
        self.assertGreaterEqual(len(summary["monthly_trend"]), 2)


    def test_api_expenses_date_range(self):
        self.add(title="Early", spent_on="2026-01-05")
        self.add(title="Target", spent_on="2026-01-20")
        resp = self.client.get("/api/expenses?date_from=2026-01-10&date_to=2026-01-31")
        self.assertEqual([e["title"] for e in resp.get_json()], ["Target"])


    def test_edit_expense_route(self):
        self.add(title="Old", amount="50")
        expense_id = self.client.get("/api/expenses").get_json()[0]["id"]
        resp = self.client.post(
            f"/edit/{expense_id}",
            data={"title": "Edited", "amount": "75", "category": "Food",
                  "spent_on": "2026-01-15", "note": ""},
            follow_redirects=True,
        )
        self.assertIn(b"Expense updated.", resp.data)
        self.assertEqual(self.client.get(f"/api/expenses/{expense_id}").get_json()["title"], "Edited")


if __name__ == "__main__":
    unittest.main()
