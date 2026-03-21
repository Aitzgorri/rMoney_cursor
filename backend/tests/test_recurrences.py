from fastapi.testclient import TestClient


def test_create_and_get_recurrence(client: TestClient):
    res = client.post("/recurrences/", json={
        "frequency": "monthly", "next_due_date": "2025-02-01"
    })
    assert res.status_code == 201
    assert res.json()["frequency"] == "monthly"
    rid = res.json()["id"]
    assert client.get(f"/recurrences/{rid}").status_code == 200


def test_list_recurrences(client: TestClient):
    client.post("/recurrences/", json={"frequency": "weekly", "next_due_date": "2025-01-07"})
    client.post("/recurrences/", json={"frequency": "yearly", "next_due_date": "2025-12-31"})
    res = client.get("/recurrences/")
    assert len(res.json()) == 2


def test_update_recurrence(client: TestClient):
    r = client.post("/recurrences/", json={
        "frequency": "daily", "next_due_date": "2025-01-01"
    })
    rid = r.json()["id"]
    res = client.patch(f"/recurrences/{rid}", json={"frequency": "weekly"})
    assert res.json()["frequency"] == "weekly"


def test_delete_recurrence(client: TestClient):
    r = client.post("/recurrences/", json={"frequency": "monthly", "next_due_date": "2025-03-01"})
    rid = r.json()["id"]
    assert client.delete(f"/recurrences/{rid}").status_code == 204
    assert client.get(f"/recurrences/{rid}").status_code == 404


def test_get_nonexistent_recurrence_returns_404(client: TestClient):
    assert client.get("/recurrences/99999").status_code == 404
