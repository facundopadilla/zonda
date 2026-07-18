"""Tests for admin login, PUT/DELETE auth guard, and CSV export."""

from __future__ import annotations

from tests.conftest import make_report


def test_admin_login_ok(client):
    response = client.post(
        "/api/admin/login", json={"username": "testadmin", "password": "testpassword123"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert isinstance(body["access_token"], str) and body["access_token"]


def test_admin_login_bad_password(client):
    response = client.post(
        "/api/admin/login", json={"username": "testadmin", "password": "wrong"}
    )
    assert response.status_code == 401


def test_admin_login_bad_username(client):
    response = client.post(
        "/api/admin/login", json={"username": "nobody", "password": "testpassword123"}
    )
    assert response.status_code == 401


def test_admin_login_rate_limited(client, monkeypatch):
    from app.config import get_settings
    from app.security import rate_limiter

    monkeypatch.setenv("ZONDA_RATE_LIMIT_ADMIN_LOGIN_PER_MINUTE", "2")
    get_settings.cache_clear()
    rate_limiter.reset()

    payload = {"username": "testadmin", "password": "wrong"}
    r1 = client.post("/api/admin/login", json=payload)
    r2 = client.post("/api/admin/login", json=payload)
    r3 = client.post("/api/admin/login", json=payload)

    assert r1.status_code == 401
    assert r2.status_code == 401
    assert r3.status_code == 429

    get_settings.cache_clear()


def test_put_report_requires_bearer(client):
    report = make_report(client).json()
    response = client.put(f"/api/reports/{report['id']}", json={"status": "verified"})
    assert response.status_code == 401


def test_put_report_rejects_invalid_bearer(client):
    report = make_report(client).json()
    response = client.put(
        f"/api/reports/{report['id']}",
        json={"status": "verified"},
        headers={"Authorization": "Bearer not-a-real-token"},
    )
    assert response.status_code == 403


def test_put_report_with_valid_bearer(client, auth_headers):
    report = make_report(client).json()
    response = client.put(
        f"/api/reports/{report['id']}",
        json={"status": "verified", "severity": "high"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "verified"
    assert body["severity"] == "high"


def test_delete_report_requires_bearer(client):
    report = make_report(client).json()
    response = client.delete(f"/api/reports/{report['id']}")
    assert response.status_code == 401


def test_delete_report_with_valid_bearer(client, auth_headers):
    report = make_report(client).json()
    response = client.delete(f"/api/reports/{report['id']}", headers=auth_headers)
    assert response.status_code == 204

    fetched = client.get(f"/api/reports/{report['id']}")
    assert fetched.status_code == 404


def test_csv_export_requires_bearer(client):
    response = client.get("/api/admin/reports.csv")
    assert response.status_code == 401


def test_csv_export_content(client, auth_headers):
    make_report(client, category="incendio", description="Normal description")
    response = client.get("/api/admin/reports.csv", headers=auth_headers)
    assert response.status_code == 200
    assert "attachment" in response.headers["content-disposition"]
    content = response.text
    assert "incendio" in content
    assert "Normal description" in content


def test_csv_export_escapes_formula_injection(client, auth_headers):
    make_report(client, category="incendio", description="=cmd|'/c calc'!A1")
    response = client.get("/api/admin/reports.csv", headers=auth_headers)
    content = response.text
    assert "'=cmd" in content
    # Ensure the raw dangerous prefix isn't present unescaped in a cell start.
    assert "\n=cmd" not in content
