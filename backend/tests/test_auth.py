"""
Tests for authentication service utilities, middleware, and auth endpoints.
"""

import dataclasses
import secrets

import pytest

from config import settings as real_settings
from services.auth import create_token, hash_password, verify_password, verify_token


# ---------------------------------------------------------------------------
# Auth service unit tests
# ---------------------------------------------------------------------------


class TestPasswordHashing:
    def test_hash_verify_roundtrip(self):
        hashed = hash_password("hunter2")
        assert verify_password("hunter2", hashed)

    def test_wrong_password_rejected(self):
        hashed = hash_password("correct")
        assert not verify_password("wrong", hashed)

    def test_different_hashes_for_same_password(self):
        h1 = hash_password("same")
        h2 = hash_password("same")
        assert h1 != h2  # bcrypt uses random salt

    def test_verify_invalid_hash_returns_false(self):
        assert not verify_password("anything", "not-a-valid-hash")


class TestJwtTokens:
    def test_valid_token_is_accepted(self):
        secret = secrets.token_hex(32)
        token = create_token(secret, expiry_hours=1)
        assert verify_token(token, secret)

    def test_wrong_secret_rejected(self):
        token = create_token(secrets.token_hex(32), expiry_hours=1)
        assert not verify_token(token, secrets.token_hex(32))

    def test_expired_token_rejected(self):
        secret = secrets.token_hex(32)
        token = create_token(secret, expiry_hours=-1)  # already expired
        assert not verify_token(token, secret)

    def test_malformed_token_rejected(self):
        assert not verify_token("not.a.jwt", secrets.token_hex(32))

    def test_empty_token_rejected(self):
        assert not verify_token("", secrets.token_hex(32))


# ---------------------------------------------------------------------------
# Helpers to build test Settings variants
# ---------------------------------------------------------------------------


def _settings_localhost():
    """Settings with network_mode=False (default)."""
    return dataclasses.replace(real_settings, network_mode=False, password_hash=None)


def _settings_network(password: str = "secret123"):
    hashed = hash_password(password)
    return dataclasses.replace(
        real_settings,
        network_mode=True,
        password_hash=hashed,
        jwt_secret=secrets.token_hex(32),
    )


# ---------------------------------------------------------------------------
# Auth status endpoint
# ---------------------------------------------------------------------------


class TestAuthStatus:
    def test_status_returns_200(self, client):
        r = client.get("/auth/status")
        assert r.status_code == 200

    def test_status_fields(self, client, monkeypatch):
        monkeypatch.setattr("routers.auth.settings", _settings_localhost())
        r = client.get("/auth/status")
        body = r.json()
        assert "network_mode" in body
        assert "password_configured" in body
        assert "jwt_expiry_hours" in body

    def test_status_reflects_network_mode(self, client, monkeypatch):
        net_settings = _settings_network()
        monkeypatch.setattr("routers.auth.settings", net_settings)
        r = client.get("/auth/status")
        assert r.json()["network_mode"] is True
        assert r.json()["password_configured"] is True


# ---------------------------------------------------------------------------
# Login endpoint
# ---------------------------------------------------------------------------


class TestLogin:
    def test_localhost_login_no_password_needed(self, client, monkeypatch):
        monkeypatch.setattr("routers.auth.settings", _settings_localhost())
        r = client.post("/auth/login", json={"password": ""})
        assert r.status_code == 200
        assert "access_token" in r.json()

    def test_network_login_correct_password(self, client, monkeypatch):
        net_settings = _settings_network("mypassword")
        monkeypatch.setattr("routers.auth.settings", net_settings)
        r = client.post("/auth/login", json={"password": "mypassword"})
        assert r.status_code == 200
        token = r.json()["access_token"]
        assert verify_token(token, net_settings.jwt_secret)

    def test_network_login_wrong_password(self, client, monkeypatch):
        monkeypatch.setattr("routers.auth.settings", _settings_network("correct"))
        r = client.post("/auth/login", json={"password": "wrong"})
        assert r.status_code == 401

    def test_network_login_no_password_configured(self, client, monkeypatch):
        s = dataclasses.replace(real_settings, network_mode=True, password_hash=None)
        monkeypatch.setattr("routers.auth.settings", s)
        r = client.post("/auth/login", json={"password": "anything"})
        assert r.status_code == 403

    def test_token_type_is_bearer(self, client, monkeypatch):
        monkeypatch.setattr("routers.auth.settings", _settings_localhost())
        r = client.post("/auth/login", json={"password": ""})
        assert r.json()["token_type"] == "bearer"


# ---------------------------------------------------------------------------
# Password setup endpoint
# ---------------------------------------------------------------------------


class TestSetupPassword:
    def test_set_initial_password(self, client, monkeypatch):
        s = dataclasses.replace(real_settings, network_mode=False, password_hash=None)
        monkeypatch.setattr("routers.auth.settings", s)
        monkeypatch.setattr("routers.auth.settings.save", lambda: None)
        r = client.post("/auth/password", json={"new_password": "newpass123"})
        assert r.status_code == 200

    def test_change_password_with_correct_current(self, client, monkeypatch):
        s = _settings_network("oldpass")
        monkeypatch.setattr("routers.auth.settings", s)
        monkeypatch.setattr("routers.auth.settings.save", lambda: None)
        r = client.post(
            "/auth/password",
            json={"new_password": "newpass456", "current_password": "oldpass"},
        )
        assert r.status_code == 200

    def test_change_password_wrong_current(self, client, monkeypatch):
        s = _settings_network("realpass")
        monkeypatch.setattr("routers.auth.settings", s)
        r = client.post(
            "/auth/password",
            json={"new_password": "new", "current_password": "wrongpass"},
        )
        assert r.status_code == 401

    def test_change_password_missing_current_when_set(self, client, monkeypatch):
        s = _settings_network("existing")
        monkeypatch.setattr("routers.auth.settings", s)
        r = client.post("/auth/password", json={"new_password": "newone"})
        assert r.status_code == 422

    def test_blank_new_password_rejected(self, client, monkeypatch):
        s = dataclasses.replace(real_settings, network_mode=False, password_hash=None)
        monkeypatch.setattr("routers.auth.settings", s)
        r = client.post("/auth/password", json={"new_password": "  "})
        assert r.status_code == 422


# ---------------------------------------------------------------------------
# Network mode toggle
# ---------------------------------------------------------------------------


class TestNetworkModeToggle:
    def test_enable_network_mode(self, client, monkeypatch):
        s = dataclasses.replace(
            real_settings, network_mode=False, password_hash=hash_password("p")
        )
        monkeypatch.setattr("routers.auth.settings", s)
        monkeypatch.setattr("routers.auth.settings.save", lambda: None)
        r = client.patch("/auth/network-mode", json={"enabled": True})
        assert r.status_code == 200
        assert r.json()["network_mode"] is True

    def test_enable_without_password_returns_422(self, client, monkeypatch):
        s = dataclasses.replace(real_settings, network_mode=False, password_hash=None)
        monkeypatch.setattr("routers.auth.settings", s)
        r = client.patch("/auth/network-mode", json={"enabled": True})
        assert r.status_code == 422

    def test_disable_network_mode(self, client, monkeypatch):
        s = _settings_network()
        monkeypatch.setattr("routers.auth.settings", s)
        monkeypatch.setattr("routers.auth.settings.save", lambda: None)
        r = client.patch("/auth/network-mode", json={"enabled": False})
        assert r.status_code == 200
        assert r.json()["network_mode"] is False


# ---------------------------------------------------------------------------
# JWT middleware integration
# ---------------------------------------------------------------------------


class TestJWTMiddleware:
    """
    Integration tests that verify the middleware behaviour end-to-end
    via the TestClient (which sends real HTTP requests through the ASGI app).
    """

    def _net_settings(self):
        return _settings_network("secret")

    def test_localhost_mode_no_token_allowed(self, client, monkeypatch):
        monkeypatch.setattr("middleware.auth.settings", _settings_localhost())
        r = client.get("/accounts/")
        assert r.status_code == 200

    def test_network_mode_no_token_rejected(self, client, monkeypatch):
        monkeypatch.setattr("middleware.auth.settings", self._net_settings())
        r = client.get("/accounts/")
        assert r.status_code == 401

    def test_network_mode_valid_token_allowed(self, client, monkeypatch):
        net_s = self._net_settings()
        monkeypatch.setattr("middleware.auth.settings", net_s)
        token = create_token(net_s.jwt_secret, 1)
        r = client.get("/accounts/", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200

    def test_network_mode_invalid_token_rejected(self, client, monkeypatch):
        monkeypatch.setattr("middleware.auth.settings", self._net_settings())
        r = client.get("/accounts/", headers={"Authorization": "Bearer bad.token.here"})
        assert r.status_code == 401

    def test_health_exempt_in_network_mode(self, client, monkeypatch):
        monkeypatch.setattr("middleware.auth.settings", self._net_settings())
        r = client.get("/health")
        assert r.status_code == 200

    def test_auth_login_exempt_in_network_mode(self, client, monkeypatch):
        net_s = self._net_settings()
        monkeypatch.setattr("middleware.auth.settings", net_s)
        # login endpoint must be reachable without a token
        r = client.post("/auth/login", json={"password": "secret"})
        # might 200 or 401 depending on password, but not 401 from middleware
        assert r.status_code != 401 or "Invalid password" in r.json().get("detail", "")

    def test_network_mode_missing_bearer_prefix(self, client, monkeypatch):
        monkeypatch.setattr("middleware.auth.settings", self._net_settings())
        r = client.get("/accounts/", headers={"Authorization": "Token abc"})
        assert r.status_code == 401
