from fastapi.testclient import TestClient


def test_create_expense_category(client: TestClient):
    res = client.post("/categories/", json={"name": "Food", "type": "expense"})
    assert res.status_code == 201
    assert res.json()["type"] == "expense"


def test_create_income_category(client: TestClient):
    res = client.post("/categories/", json={"name": "Salary", "type": "income"})
    assert res.status_code == 201
    assert res.json()["type"] == "income"


def test_list_categories_filtered_by_type(client: TestClient):
    client.post("/categories/", json={"name": "Rent", "type": "expense"})
    client.post("/categories/", json={"name": "Freelance", "type": "income"})
    res = client.get("/categories/?type=expense")
    types = {c["type"] for c in res.json()}
    assert types == {"expense"}


def test_duplicate_category_returns_409(client: TestClient):
    client.post("/categories/", json={"name": "Groceries"})
    assert client.post("/categories/", json={"name": "Groceries"}).status_code == 409


def test_update_category(client: TestClient):
    r = client.post("/categories/", json={"name": "Travel", "type": "expense"})
    res = client.patch(f"/categories/{r.json()['id']}", json={"name": "Holidays"})
    assert res.json()["name"] == "Holidays"
    assert res.json()["type"] == "expense"


def test_delete_category(client: TestClient):
    r = client.post("/categories/", json={"name": "Misc"})
    cid = r.json()["id"]
    assert client.delete(f"/categories/{cid}").status_code == 204
    assert client.get(f"/categories/{cid}").status_code == 404
