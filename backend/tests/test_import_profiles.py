"""Tests for import profile CRUD endpoints."""


def _profile_payload(name="My Bank CSV", source="my_bank", mappings='{"date":"Date"}'):
    return {"name": name, "source": source, "field_mappings": mappings}


class TestListImportProfiles:
    def test_empty_list(self, client):
        r = client.get("/import-profiles/")
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_list_contains_created_profiles(self, client):
        client.post("/import-profiles/", json=_profile_payload("Alpha Bank"))
        r = client.get("/import-profiles/")
        names = [p["name"] for p in r.json()]
        assert "Alpha Bank" in names


class TestCreateImportProfile:
    def test_create_returns_201(self, client):
        r = client.post("/import-profiles/", json=_profile_payload("My HSBC Profile"))
        assert r.status_code == 201
        body = r.json()
        assert body["name"] == "My HSBC Profile"
        assert body["source"] == "my_bank"
        assert "id" in body
        assert "created_at" in body

    def test_duplicate_name_returns_409(self, client):
        payload = _profile_payload("Duplicate Profile")
        client.post("/import-profiles/", json=payload)
        r = client.post("/import-profiles/", json=payload)
        assert r.status_code == 409


class TestGetImportProfile:
    def test_get_existing(self, client):
        created = client.post("/import-profiles/", json=_profile_payload("Get Me")).json()
        r = client.get(f"/import-profiles/{created['id']}")
        assert r.status_code == 200
        assert r.json()["name"] == "Get Me"

    def test_get_missing_returns_404(self, client):
        r = client.get("/import-profiles/99999")
        assert r.status_code == 404


class TestUpdateImportProfile:
    def test_partial_update(self, client):
        created = client.post("/import-profiles/", json=_profile_payload("Update Me")).json()
        r = client.patch(
            f"/import-profiles/{created['id']}",
            json={"source": "new_bank"},
        )
        assert r.status_code == 200
        assert r.json()["source"] == "new_bank"
        assert r.json()["name"] == "Update Me"

    def test_rename_to_existing_name_returns_409(self, client):
        a = client.post("/import-profiles/", json=_profile_payload("Profile A")).json()
        client.post("/import-profiles/", json=_profile_payload("Profile B"))
        r = client.patch(f"/import-profiles/{a['id']}", json={"name": "Profile B"})
        assert r.status_code == 409

    def test_update_missing_returns_404(self, client):
        r = client.patch("/import-profiles/99999", json={"source": "x"})
        assert r.status_code == 404


class TestDeleteImportProfile:
    def test_delete_returns_204(self, client):
        created = client.post("/import-profiles/", json=_profile_payload("Delete Me")).json()
        r = client.delete(f"/import-profiles/{created['id']}")
        assert r.status_code == 204

    def test_delete_then_get_returns_404(self, client):
        created = client.post("/import-profiles/", json=_profile_payload("Gone Soon")).json()
        client.delete(f"/import-profiles/{created['id']}")
        r = client.get(f"/import-profiles/{created['id']}")
        assert r.status_code == 404

    def test_delete_missing_returns_404(self, client):
        r = client.delete("/import-profiles/99999")
        assert r.status_code == 404
