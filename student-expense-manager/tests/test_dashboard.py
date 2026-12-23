from datetime import date, timedelta
from io import BytesIO

import pytest

from app import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app({"TESTING": True, "DATABASE_URL": f"sqlite:///{tmp_path}/test.db"})
    return app.test_client()


def test_creation_returns_inserted_row_even_when_another_is_pinned(client):
    item = dict(title="Lunch", category="Food", amount=35)
    first = client.post("/api/expenses", json=item).get_json()
    client.post(f"/toggle-pin/{first['id']}")
    response = client.post("/api/expenses", json=dict(item, title="Tea", spent_on="2020-01-01"))
    assert response.status_code == 201
    assert response.json["title"] == "Tea"
    assert response.json["id"] != first["id"]


@pytest.mark.parametrize("value", [{"title": []}, {"note": 1}, {"amount": True},
                                   {"amount": 100000000}, {"category": {}}, {"spent_on": 42}])
def test_invalid_json_fields(client, value):
    data = dict(title="Lunch", category="Food", amount=35)
    assert client.post("/api/expenses", json={**data, **value}).status_code == 400
    assert client.get("/api/expenses").json == []


def test_month_boundaries(client):
    first = date.today().replace(day=1)
    end = first - timedelta(days=1)
    for day, amount in [(first, 20), (end, 50), (end.replace(day=1) - timedelta(days=1), 10)]:
        client.post("/api/expenses", json=dict(title="Lunch", category="Food",
                                               amount=amount, spent_on=day.isoformat()))
    summary = client.get("/api/summary").json
    assert summary["previous_month"] == 50
    assert summary["this_month"] == 20
    assert "₹30.00 less this month" in client.get("/").text


def test_csv_payment_and_extra_columns(client):
    data = b"Title,Amount,Payment_method\nLunch,45,Cash\nBad,3,Card,extra\n"
    result = client.post("/import", data={"file": (BytesIO(data), "data.csv")}, follow_redirects=True)
    assert "Skipped 1 invalid row" in result.text
    assert [x["payment_method"] for x in client.get("/api/expenses").json] == ["Cash"]


def test_coach_counts_only_current_month_housing(client):
    previous = date.today().replace(day=1) - timedelta(days=1)
    for category, amount, day in [
        ("Rent & Utilities", 1200, date.today()),
        ("Rent & Utilities", 900, previous),
        ("Food", 200, date.today()),
    ]:
        response = client.post("/api/expenses", json={
            "title": "Bill", "amount": amount, "category": category, "spent_on": day.isoformat()
        })
        assert response.status_code == 201
    assert client.get("/api/summary").json["housing_paid"] == 1200
    page = client.get("/?category=Food").text
    assert 'data-rent="1200.0"' in page
    assert 'data-spent="1400.0"' in page


@pytest.mark.parametrize(("path", "marker"), [
    ("/", 'id="template-bar"'),
    ("/analytics", 'id="weekly-review"'),
    ("/goals", 'id="goals-grid"'),
    ("/expenses", 'id="filter-form"'),
    ("/quests", 'id="mission-split"'),
])
def test_student_pages(client, path, marker):
    response = client.get(path)
    assert response.status_code == 200
    assert marker in response.text
    assert 'aria-current="page"' in response.text
    assert 'id="ask"' in response.text
    assert ('id="filter-form"' in response.text) == (path == "/expenses")


def test_add_returns_to_expenses_page(client):
    response = client.post("/add", data=dict(title="Coffee", category="Food",
                                            amount="40", return_page="expenses"))
    assert response.location == "/expenses"
    assert "Coffee" in client.get(response.location).text
    assert "Coffee" not in client.get("/goals").text
