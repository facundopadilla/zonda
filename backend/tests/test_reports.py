"""Tests for report creation, validation, listing, and retrieval."""

from __future__ import annotations

from tests.conftest import make_report


def test_create_report_happy_path_default_severity(client):
    response = make_report(client, category="incendio", description="Fuego en el monte")
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["category"] == "incendio"
    assert body["severity"] == "medium"
    assert body["description"] == "Fuego en el monte"
    assert body["status"] == "pending"
    assert body["confirmations"] == 0
    assert body["resolved_votes"] == 0
    assert body["photo_url"] is None
    assert body["created_at"].endswith("Z")
    assert body["updated_at"].endswith("Z")
    assert "id" in body


def test_create_report_explicit_severity(client):
    response = make_report(client, severity="critical")
    assert response.status_code == 201
    assert response.json()["severity"] == "critical"


def test_create_report_invalid_category(client):
    response = make_report(client, category="not-a-real-category")
    assert response.status_code == 422


def test_create_report_missing_coordinates(client):
    response = client.post("/api/reports", data={"category": "incendio", "latitude": -24.7883})
    assert response.status_code == 422


def test_create_report_out_of_bbox_coordinates(client):
    # Buenos Aires coordinates, well outside Salta bbox.
    response = make_report(client, latitude=-34.6037, longitude=-58.3816)
    assert response.status_code == 422


def test_create_report_description_too_long(client):
    response = make_report(client, description="x" * 501)
    assert response.status_code == 422


def test_create_report_description_at_limit_ok(client):
    response = make_report(client, description="x" * 500, x_forwarded_for="10.0.0.50")
    assert response.status_code == 201


def test_list_reports_default(client):
    make_report(client, category="incendio", x_forwarded_for="10.0.0.1")
    make_report(client, category="humo", x_forwarded_for="10.0.0.2")

    response = client.get("/api/reports")
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 2


def test_list_reports_filter_by_category(client):
    make_report(client, category="incendio", x_forwarded_for="10.0.0.1")
    make_report(client, category="humo", x_forwarded_for="10.0.0.2")

    response = client.get("/api/reports", params={"category": "humo"})
    body = response.json()
    assert len(body) == 1
    assert body[0]["category"] == "humo"


def test_list_reports_filter_by_status(client, auth_headers):
    r1 = make_report(client, category="incendio", x_forwarded_for="10.0.0.1").json()
    make_report(client, category="humo", x_forwarded_for="10.0.0.2")

    client.put(f"/api/reports/{r1['id']}", json={"status": "verified"}, headers=auth_headers)

    response = client.get("/api/reports", params={"status": "verified"})
    body = response.json()
    assert len(body) == 1
    assert body[0]["id"] == r1["id"]


def test_list_reports_filter_by_hours(client):
    make_report(client, category="incendio", x_forwarded_for="10.0.0.1")

    response = client.get("/api/reports", params={"hours": 24})
    assert len(response.json()) == 1

    response = client.get("/api/reports", params={"hours": 0})
    # hours=0 is falsy -> filter skipped entirely (still returns the report)
    assert response.status_code == 200


def test_list_reports_newest_first(client):
    r1 = make_report(client, category="incendio", x_forwarded_for="10.0.0.1").json()
    r2 = make_report(client, category="humo", x_forwarded_for="10.0.0.2").json()

    response = client.get("/api/reports")
    body = response.json()
    ids_in_order = [r["id"] for r in body]
    assert ids_in_order.index(r2["id"]) < ids_in_order.index(r1["id"])


def test_get_report_by_id(client):
    created = make_report(client).json()
    response = client.get(f"/api/reports/{created['id']}")
    assert response.status_code == 200
    assert response.json()["id"] == created["id"]


def test_get_report_not_found(client):
    response = client.get("/api/reports/999999")
    assert response.status_code == 404
