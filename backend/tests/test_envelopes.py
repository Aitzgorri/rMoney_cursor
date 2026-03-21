from fastapi.testclient import TestClient


def test_create_and_get_envelope(client: TestClient):
    res = client.post("/envelopes/", json={"name": "Groceries Budget"})
    assert res.status_code == 201
    eid = res.json()["id"]
    assert client.get(f"/envelopes/{eid}").json()["name"] == "Groceries Budget"


def test_list_envelopes(client: TestClient):
    client.post("/envelopes/", json={"name": "Alpha"})
    client.post("/envelopes/", json={"name": "Beta"})
    res = client.get("/envelopes/")
    assert len(res.json()) == 2
    assert res.json()[0]["name"] == "Alpha"  # ordered by name


def test_duplicate_envelope_returns_409(client: TestClient):
    client.post("/envelopes/", json={"name": "Unique"})
    assert client.post("/envelopes/", json={"name": "Unique"}).status_code == 409


def test_update_envelope(client: TestClient):
    r = client.post("/envelopes/", json={"name": "Old Envelope"})
    res = client.patch(f"/envelopes/{r.json()['id']}", json={"name": "New Envelope"})
    assert res.json()["name"] == "New Envelope"


def test_delete_envelope(client: TestClient):
    r = client.post("/envelopes/", json={"name": "ToDelete"})
    eid = r.json()["id"]
    assert client.delete(f"/envelopes/{eid}").status_code == 204
    assert client.get(f"/envelopes/{eid}").status_code == 404


def test_get_nonexistent_envelope_returns_404(client: TestClient):
    assert client.get("/envelopes/99999").status_code == 404
