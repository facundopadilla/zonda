"""Tests for OpenStreetMap POIs integration: Overpass parsing, caching, rate limiting.

All upstream calls are mocked (monkeypatch httpx.post) — no live network.
"""

from __future__ import annotations

import httpx
import pytest

# A point inside the Salta bbox (LAT_MIN=-26.9, LAT_MAX=-21.6, LON_MIN=-69.0, LON_MAX=-61.6).
IN_BBOX_LAT = -24.7883
IN_BBOX_LON = -65.4106


def _node(element_id=1, amenity="fire_station", tags=None, lat=IN_BBOX_LAT, lon=IN_BBOX_LON):
    full_tags = {"amenity": amenity}
    if tags:
        full_tags.update(tags)
    return {"type": "node", "id": element_id, "lat": lat, "lon": lon, "tags": full_tags}


def _way(element_id=2, amenity="police", tags=None, center=None, lat=IN_BBOX_LAT, lon=IN_BBOX_LON):
    full_tags = {"amenity": amenity}
    if tags:
        full_tags.update(tags)
    element = {"type": "way", "id": element_id, "tags": full_tags}
    if center is not False:
        element["center"] = center if center is not None else {"lat": lat, "lon": lon}
    return element


class _FakeResponse:
    def __init__(self, payload=None, status_code: int = 200):
        self._payload = payload if payload is not None else {"elements": []}
        self.status_code = status_code
        self.text = ""

    def raise_for_status(self):
        if self.status_code >= 400:
            request = httpx.Request("POST", "https://overpass-api.de/api/interpreter")
            response = httpx.Response(self.status_code, request=request, text=self.text)
            raise httpx.HTTPStatusError("error", request=request, response=response)

    def json(self):
        return self._payload


def _mock_httpx_post(monkeypatch, responses):
    """responses: list of _FakeResponse or Exception, consumed in call order."""
    calls = {"n": 0}

    def fake_post(url, data=None, headers=None, timeout=None, **kwargs):
        idx = calls["n"]
        calls["n"] += 1
        item = responses[idx] if idx < len(responses) else responses[-1]
        if isinstance(item, Exception):
            raise item
        # Verify the User-Agent header and form field are being set correctly.
        assert headers.get("User-Agent") == "zonda-salta/1.0"
        assert "data" in data
        return item

    monkeypatch.setattr(httpx, "post", fake_post)
    return calls


# --------------------------------------------------------------------------
# Basic contract
# --------------------------------------------------------------------------


def test_pois_basic_contract(client, monkeypatch):
    _mock_httpx_post(monkeypatch, [_FakeResponse({"elements": [_node()]})])
    response = client.get("/api/pois")
    assert response.status_code == 200
    body = response.json()
    assert "updated_at" in body
    assert body["updated_at"].endswith("Z")
    assert len(body["pois"]) == 1


# --------------------------------------------------------------------------
# Element parsing
# --------------------------------------------------------------------------


def test_parses_node_element_with_direct_lat_lon(client, monkeypatch):
    _mock_httpx_post(
        monkeypatch,
        [_FakeResponse({"elements": [_node(element_id=123, lat=IN_BBOX_LAT, lon=IN_BBOX_LON)]})],
    )
    response = client.get("/api/pois")
    assert response.status_code == 200
    pois = response.json()["pois"]
    assert len(pois) == 1
    assert pois[0]["id"] == "n123"
    assert pois[0]["latitude"] == IN_BBOX_LAT
    assert pois[0]["longitude"] == IN_BBOX_LON


def test_parses_way_element_with_center(client, monkeypatch):
    _mock_httpx_post(
        monkeypatch,
        [
            _FakeResponse(
                {
                    "elements": [
                        _way(element_id=456, center={"lat": IN_BBOX_LAT, "lon": IN_BBOX_LON})
                    ]
                }
            )
        ],
    )
    response = client.get("/api/pois")
    assert response.status_code == 200
    pois = response.json()["pois"]
    assert len(pois) == 1
    assert pois[0]["id"] == "w456"
    assert pois[0]["latitude"] == IN_BBOX_LAT
    assert pois[0]["longitude"] == IN_BBOX_LON


def test_skips_way_element_without_center(client, monkeypatch):
    _mock_httpx_post(
        monkeypatch,
        [
            _FakeResponse(
                {
                    "elements": [
                        _way(element_id=789, center=False),
                        _node(element_id=1),
                    ]
                }
            )
        ],
    )
    response = client.get("/api/pois")
    assert response.status_code == 200
    pois = response.json()["pois"]
    assert len(pois) == 1
    assert pois[0]["id"] == "n1"


def test_skips_element_with_unrecognized_amenity(client, monkeypatch):
    _mock_httpx_post(
        monkeypatch,
        [
            _FakeResponse(
                {
                    "elements": [
                        _node(element_id=1, amenity="restaurant"),
                        _node(element_id=2, amenity="fire_station"),
                    ]
                }
            )
        ],
    )
    response = client.get("/api/pois")
    assert response.status_code == 200
    pois = response.json()["pois"]
    assert len(pois) == 1
    assert pois[0]["id"] == "n2"


def test_dedupes_by_composed_id_keeping_first(client, monkeypatch):
    _mock_httpx_post(
        monkeypatch,
        [
            _FakeResponse(
                {
                    "elements": [
                        _node(element_id=1, tags={"name": "First"}),
                        _node(element_id=1, tags={"name": "Second"}),
                    ]
                }
            )
        ],
    )
    response = client.get("/api/pois")
    assert response.status_code == 200
    pois = response.json()["pois"]
    assert len(pois) == 1
    assert pois[0]["name"] == "First"


# --------------------------------------------------------------------------
# Kind mapping + name fallback
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "amenity,kind,fallback_name",
    [
        ("fire_station", "bomberos", "Bomberos"),
        ("police", "policia", "Policía"),
        ("veterinary", "veterinarias", "Veterinaria"),
    ],
)
def test_kind_mapping_and_name_fallback(client, monkeypatch, amenity, kind, fallback_name):
    _mock_httpx_post(
        monkeypatch,
        [_FakeResponse({"elements": [_node(element_id=1, amenity=amenity)]})],
    )
    response = client.get("/api/pois")
    assert response.status_code == 200
    pois = response.json()["pois"]
    assert len(pois) == 1
    assert pois[0]["kind"] == kind
    assert pois[0]["name"] == fallback_name


def test_uses_tags_name_when_present(client, monkeypatch):
    _mock_httpx_post(
        monkeypatch,
        [
            _FakeResponse(
                {"elements": [_node(element_id=1, tags={"name": "Bomberos Voluntarios Salta"})]}
            )
        ],
    )
    response = client.get("/api/pois")
    assert response.status_code == 200
    pois = response.json()["pois"]
    assert pois[0]["name"] == "Bomberos Voluntarios Salta"


# --------------------------------------------------------------------------
# Address composition
# --------------------------------------------------------------------------


def test_address_composed_with_street_and_housenumber(client, monkeypatch):
    _mock_httpx_post(
        monkeypatch,
        [
            _FakeResponse(
                {
                    "elements": [
                        _node(
                            element_id=1,
                            tags={"addr:street": "Av. Belgrano", "addr:housenumber": "123"},
                        )
                    ]
                }
            )
        ],
    )
    response = client.get("/api/pois")
    pois = response.json()["pois"]
    assert pois[0]["address"] == "Av. Belgrano 123"


def test_address_street_only(client, monkeypatch):
    _mock_httpx_post(
        monkeypatch,
        [_FakeResponse({"elements": [_node(element_id=1, tags={"addr:street": "Av. Belgrano"})]})],
    )
    response = client.get("/api/pois")
    pois = response.json()["pois"]
    assert pois[0]["address"] == "Av. Belgrano"


def test_address_null_when_no_street(client, monkeypatch):
    _mock_httpx_post(
        monkeypatch,
        [_FakeResponse({"elements": [_node(element_id=1, tags={"addr:housenumber": "123"})]})],
    )
    response = client.get("/api/pois")
    pois = response.json()["pois"]
    assert pois[0]["address"] is None


# --------------------------------------------------------------------------
# Phone resolution
# --------------------------------------------------------------------------


def test_phone_prefers_tags_phone(client, monkeypatch):
    _mock_httpx_post(
        monkeypatch,
        [
            _FakeResponse(
                {
                    "elements": [
                        _node(
                            element_id=1,
                            tags={"phone": "+543874000000", "contact:phone": "+543874111111"},
                        )
                    ]
                }
            )
        ],
    )
    response = client.get("/api/pois")
    pois = response.json()["pois"]
    assert pois[0]["phone"] == "+543874000000"


def test_phone_falls_back_to_contact_phone(client, monkeypatch):
    _mock_httpx_post(
        monkeypatch,
        [_FakeResponse({"elements": [_node(element_id=1, tags={"contact:phone": "+543874111111"})]})],
    )
    response = client.get("/api/pois")
    pois = response.json()["pois"]
    assert pois[0]["phone"] == "+543874111111"


def test_phone_null_when_neither_present(client, monkeypatch):
    _mock_httpx_post(monkeypatch, [_FakeResponse({"elements": [_node(element_id=1)]})])
    response = client.get("/api/pois")
    pois = response.json()["pois"]
    assert pois[0]["phone"] is None


# --------------------------------------------------------------------------
# Cache behavior
# --------------------------------------------------------------------------


def test_second_call_is_served_from_cache_no_upstream_call(client, monkeypatch):
    calls = _mock_httpx_post(monkeypatch, [_FakeResponse({"elements": [_node()]})])
    r1 = client.get("/api/pois")
    assert r1.status_code == 200
    assert calls["n"] == 1

    r2 = client.get("/api/pois")
    assert r2.status_code == 200
    assert calls["n"] == 1  # no new upstream call


def test_stale_cache_served_on_upstream_error(client, monkeypatch):
    # First call succeeds and populates cache.
    _mock_httpx_post(monkeypatch, [_FakeResponse({"elements": [_node()]})])
    r1 = client.get("/api/pois")
    assert r1.status_code == 200

    # Force cache to be considered stale by clearing the fresh half only.
    from app.services.pois import pois_cache

    pois_cache._fresh = None

    # Now upstream fails entirely; should serve the stale copy instead of 502.
    _mock_httpx_post(monkeypatch, [httpx.ConnectError("boom")])
    r2 = client.get("/api/pois")
    assert r2.status_code == 200
    assert len(r2.json()["pois"]) == 1


def test_502_when_upstream_fails_and_no_cache(client, monkeypatch):
    _mock_httpx_post(monkeypatch, [httpx.ConnectError("boom")])
    response = client.get("/api/pois")
    assert response.status_code == 502
    assert response.json() == {"detail": "No pudimos obtener los puntos de interés."}


# --------------------------------------------------------------------------
# Rate limiting
# --------------------------------------------------------------------------


def test_rate_limit_enforced(client, monkeypatch):
    monkeypatch.setenv("ZONDA_RATE_LIMIT_POIS_PER_MINUTE", "2")
    from app.config import get_settings

    get_settings.cache_clear()
    try:
        _mock_httpx_post(monkeypatch, [_FakeResponse({"elements": [_node()]})])
        headers = {"X-Real-IP": "9.9.9.9"}
        r1 = client.get("/api/pois", headers=headers)
        r2 = client.get("/api/pois", headers=headers)
        r3 = client.get("/api/pois", headers=headers)
        assert r1.status_code == 200
        assert r2.status_code == 200
        assert r3.status_code == 429
    finally:
        get_settings.cache_clear()
