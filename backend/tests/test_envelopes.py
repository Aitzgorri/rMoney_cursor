from fastapi.testclient import TestClient


def test_create_and_get_envelope(client: TestClient):
    res = client.post("/envelopes/", json={"name": "Groceries Budget"})
    assert res.status_code == 201
    body = res.json()
    eid = body["id"]
    assert body["name"] == "Groceries Budget"
    assert body["parent_id"] is None
    assert body["display_path"] == "Groceries Budget"
    assert "available_balance" in body
    got = client.get(f"/envelopes/{eid}").json()
    assert got["name"] == "Groceries Budget"
    assert got["display_path"] == "Groceries Budget"


def test_list_envelopes_sorted_by_display_path(client: TestClient):
    client.post("/envelopes/", json={"name": "Alpha"})
    client.post("/envelopes/", json={"name": "Beta"})
    res = client.get("/envelopes/")
    data = res.json()
    user_paths = [x["display_path"] for x in data if x.get("system_role") is None]
    assert len(user_paths) == 2
    assert user_paths == sorted(user_paths, key=str.lower)


def test_duplicate_root_envelope_returns_409(client: TestClient):
    client.post("/envelopes/", json={"name": "Unique"})
    assert client.post("/envelopes/", json={"name": "Unique"}).status_code == 409


def test_same_name_under_different_parents_ok(client: TestClient):
    p = client.post("/envelopes/", json={"name": "Parent"}).json()
    a = client.post("/envelopes/", json={"name": "Subs", "parent_id": p["id"]})
    assert a.status_code == 201
    b = client.post("/envelopes/", json={"name": "Subs", "parent_id": None})
    assert b.status_code == 201


def test_child_display_path(client: TestClient):
    p = client.post("/envelopes/", json={"name": "Home"}).json()
    c = client.post("/envelopes/", json={"name": "Electric", "parent_id": p["id"]}).json()
    assert c["display_path"] == "Home › Electric"


def test_cannot_set_parent_to_descendant(client: TestClient):
    a = client.post("/envelopes/", json={"name": "A"}).json()
    b = client.post("/envelopes/", json={"name": "B", "parent_id": a["id"]}).json()
    c = client.post("/envelopes/", json={"name": "C", "parent_id": b["id"]}).json()
    assert client.patch(f"/envelopes/{a['id']}", json={"parent_id": c["id"]}).status_code == 400


def test_deletion_impact_leaf_only_self(client: TestClient):
    e = client.post("/envelopes/", json={"name": "Leaf"}).json()
    res = client.get(f"/envelopes/{e['id']}/deletion-impact")
    assert res.status_code == 200
    data = res.json()
    assert len(data["envelopes"]) == 1
    assert data["envelopes"][0]["id"] == e["id"]
    assert data["envelopes"][0]["display_path"] == "Leaf"


def test_deletion_impact_includes_subtree_sorted_by_path(client: TestClient):
    p = client.post("/envelopes/", json={"name": "Parent"}).json()
    client.post("/envelopes/", json={"name": "Zebra", "parent_id": p["id"]})
    client.post("/envelopes/", json={"name": "Alpha", "parent_id": p["id"]})
    res = client.get(f"/envelopes/{p['id']}/deletion-impact")
    assert res.status_code == 200
    paths = [x["display_path"] for x in res.json()["envelopes"]]
    assert len(paths) == 3
    assert paths == sorted(paths, key=str.lower)
    assert "Parent › Alpha" in paths
    assert "Parent › Zebra" in paths
    assert "Parent" in paths


def test_delete_parent_without_cascade_returns_409(client: TestClient):
    p = client.post("/envelopes/", json={"name": "P"}).json()
    client.post("/envelopes/", json={"name": "Child", "parent_id": p["id"]})
    res = client.delete(f"/envelopes/{p['id']}")
    assert res.status_code == 409
    assert "cascade_subenvelopes" in res.json()["detail"]


def test_delete_parent_with_cascade_removes_entire_subtree(client: TestClient):
    p = client.post("/envelopes/", json={"name": "Root"}).json()
    c1 = client.post("/envelopes/", json={"name": "C1", "parent_id": p["id"]}).json()
    client.post("/envelopes/", json={"name": "C2", "parent_id": c1["id"]})
    res = client.delete(f"/envelopes/{p['id']}?cascade_subenvelopes=true")
    assert res.status_code == 204
    remaining = client.get("/envelopes/").json()
    assert len(remaining) == 2
    assert all(x.get("system_role") is not None for x in remaining)


def test_delete_leaf_without_cascade_ok(client: TestClient):
    p = client.post("/envelopes/", json={"name": "P"}).json()
    c = client.post("/envelopes/", json={"name": "Child", "parent_id": p["id"]}).json()
    assert client.delete(f"/envelopes/{c['id']}").status_code == 204
    remaining = client.get("/envelopes/").json()
    user = [x for x in remaining if x.get("system_role") is None]
    assert len(user) == 1
    assert user[0]["id"] == p["id"]


def test_update_envelope(client: TestClient):
    r = client.post("/envelopes/", json={"name": "Old Envelope"})
    res = client.patch(f"/envelopes/{r.json()['id']}", json={"name": "New Envelope"})
    assert res.json()["name"] == "New Envelope"
    assert res.json()["display_path"] == "New Envelope"


def test_delete_envelope(client: TestClient):
    r = client.post("/envelopes/", json={"name": "ToDelete"})
    eid = r.json()["id"]
    assert client.delete(f"/envelopes/{eid}").status_code == 204
    assert client.get(f"/envelopes/{eid}").status_code == 404


def test_system_envelope_cannot_be_deleted(client: TestClient):
    res = client.get("/envelopes/")
    system = next(x for x in res.json() if x.get("system_role") == "general_expenses")
    assert client.delete(f"/envelopes/{system['id']}").status_code == 409


def test_system_envelope_must_stay_root(client: TestClient):
    res = client.get("/envelopes/")
    system = next(x for x in res.json() if x.get("system_role") == "undistributed_income")
    p = client.post("/envelopes/", json={"name": "RegularRoot"}).json()
    r = client.patch(f"/envelopes/{system['id']}", json={"parent_id": p["id"]})
    assert r.status_code == 400
    assert "top level" in r.json()["detail"].lower()


def test_get_nonexistent_envelope_returns_404(client: TestClient):
    assert client.get("/envelopes/99999").status_code == 404


def test_deletion_impact_nonexistent_returns_404(client: TestClient):
    assert client.get("/envelopes/99999/deletion-impact").status_code == 404
