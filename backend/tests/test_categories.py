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


def test_duplicate_category_same_type_returns_409(client: TestClient):
    client.post("/categories/", json={"name": "Groceries", "type": "expense"})
    assert (
        client.post("/categories/", json={"name": "Groceries", "type": "expense"}).status_code
        == 409
    )


def test_same_category_name_income_and_expense_allowed(client: TestClient):
    a = client.post("/categories/", json={"name": "Misc", "type": "expense"})
    b = client.post("/categories/", json={"name": "Misc", "type": "income"})
    assert a.status_code == 201
    assert b.status_code == 201
    assert a.json()["id"] != b.json()["id"]
    listed = client.get("/categories/").json()
    misc = [c for c in listed if c["name"] == "Misc"]
    assert len(misc) == 2
    assert {c["type"] for c in misc} == {"expense", "income"}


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


def test_create_subcategory_inherits_parent_type_and_display_path(client: TestClient):
    root = client.post("/categories/", json={"name": "Car", "type": "expense"}).json()
    sub = client.post(
        "/categories/",
        json={"name": "Gas", "type": "income", "parent_id": root["id"]},
    ).json()
    assert sub["type"] == "expense"
    assert sub["parent_id"] == root["id"]
    assert sub["display_path"] == "Car › Gas"


def test_duplicate_sibling_category_name_returns_409(client: TestClient):
    root = client.post("/categories/", json={"name": "Home", "type": "expense"}).json()
    client.post("/categories/", json={"name": "Utils", "parent_id": root["id"]})
    dup = client.post("/categories/", json={"name": "Utils", "parent_id": root["id"]})
    assert dup.status_code == 409


def test_delete_category_with_children_requires_cascade(client: TestClient):
    root = client.post("/categories/", json={"name": "Root", "type": "expense"}).json()
    client.post("/categories/", json={"name": "Child", "parent_id": root["id"]})
    assert client.delete(f"/categories/{root['id']}").status_code == 409
    assert (
        client.delete(f"/categories/{root['id']}?cascade_subcategories=true").status_code
        == 204
    )
    assert client.get(f"/categories/{root['id']}").status_code == 404


def test_category_deletion_impact_lists_subtree(client: TestClient):
    root = client.post("/categories/", json={"name": "A", "type": "expense"}).json()
    child = client.post(
        "/categories/", json={"name": "B", "parent_id": root["id"]}
    ).json()
    res = client.get(f"/categories/{root['id']}/deletion-impact")
    assert res.status_code == 200
    paths = {x["display_path"] for x in res.json()["categories"]}
    assert paths == {"A", "A › B"}
    ids = {x["id"] for x in res.json()["categories"]}
    assert ids == {root["id"], child["id"]}
