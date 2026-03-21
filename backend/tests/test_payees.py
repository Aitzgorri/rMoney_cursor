from fastapi.testclient import TestClient


def test_create_and_get_payee(client: TestClient):
    res = client.post("/payees/", json={"name": "Landlord"})
    assert res.status_code == 201
    assert res.json()["name"] == "Landlord"
    pid = res.json()["id"]
    assert client.get(f"/payees/{pid}").json()["name"] == "Landlord"


def test_duplicate_payee_returns_409(client: TestClient):
    client.post("/payees/", json={"name": "Duplicate"})
    res = client.post("/payees/", json={"name": "Duplicate"})
    assert res.status_code == 409


def test_list_payees_search(client: TestClient):
    client.post("/payees/", json={"name": "Supermarket ABC"})
    client.post("/payees/", json={"name": "Gym Club"})
    res = client.get("/payees/?search=super")
    assert len(res.json()) == 1
    assert res.json()[0]["name"] == "Supermarket ABC"


def test_update_payee(client: TestClient):
    r = client.post("/payees/", json={"name": "Old"})
    res = client.patch(f"/payees/{r.json()['id']}", json={"name": "New"})
    assert res.status_code == 200
    assert res.json()["name"] == "New"


def test_delete_payee(client: TestClient):
    r = client.post("/payees/", json={"name": "ToDelete"})
    pid = r.json()["id"]
    assert client.delete(f"/payees/{pid}").status_code == 204
    assert client.get(f"/payees/{pid}").status_code == 404


def test_get_nonexistent_payee_returns_404(client: TestClient):
    assert client.get("/payees/99999").status_code == 404
