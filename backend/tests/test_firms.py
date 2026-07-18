"""Tests for NASA FIRMS integration: CSV parsing, caching, dedup, filtering, endpoints.

All upstream calls are mocked (monkeypatch httpx.get) — no live network.
"""

from __future__ import annotations

import datetime as dt

import httpx
import pytest

# A point inside the Salta bbox (LAT_MIN=-26.9, LAT_MAX=-21.6, LON_MIN=-69.0, LON_MAX=-61.6).
IN_BBOX_LAT = -24.7883
IN_BBOX_LON = -65.4106

VIIRS_HEADER = "latitude,longitude,bright_ti4,scan,track,acq_date,acq_time,satellite,instrument,confidence,version,bright_ti5,frp,daynight"


def _now_utc() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def _row(
    lat=IN_BBOX_LAT,
    lon=IN_BBOX_LON,
    bright_ti4="330.5",
    acq_date=None,
    acq_time="1230",
    satellite="N",
    confidence="n",
    frp="12.3",
    daynight="D",
) -> str:
    if acq_date is None:
        acq_date = _now_utc().strftime("%Y-%m-%d")
    return (
        f"{lat},{lon},{bright_ti4},1.0,1.0,{acq_date},{acq_time},{satellite},"
        f"VIIRS,{confidence},2.0,300.1,{frp},{daynight}"
    )


def _csv(*rows: str) -> str:
    return VIIRS_HEADER + "\n" + "\n".join(rows) + "\n"


@pytest.fixture
def firms_configured(monkeypatch):
    from app.config import get_settings

    monkeypatch.setenv("ZONDA_FIRMS_MAP_KEY", "fake-map-key")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


class _FakeResponse:
    def __init__(self, text: str, status_code: int = 200):
        self.text = text
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            request = httpx.Request("GET", "https://firms.modaps.eosdis.nasa.gov/fake")
            response = httpx.Response(self.status_code, request=request, text=self.text)
            raise httpx.HTTPStatusError("error", request=request, response=response)


def _mock_httpx_get(monkeypatch, responses):
    """responses: list of _FakeResponse or Exception, consumed in call order."""
    calls = {"n": 0}

    def fake_get(url, timeout=None, follow_redirects=None, **kwargs):
        idx = calls["n"]
        calls["n"] += 1
        item = responses[idx] if idx < len(responses) else responses[-1]
        if isinstance(item, Exception):
            raise item
        return item

    monkeypatch.setattr(httpx, "get", fake_get)
    return calls


# --------------------------------------------------------------------------
# /api/firms/status
# --------------------------------------------------------------------------


def test_status_disabled_when_no_key(client):
    response = client.get("/api/firms/status")
    assert response.status_code == 200
    assert response.json() == {"enabled": False}


def test_status_enabled_when_key_configured(client, firms_configured):
    response = client.get("/api/firms/status")
    assert response.status_code == 200
    assert response.json() == {"enabled": True}


# --------------------------------------------------------------------------
# /api/firms/hotspots — basic contract
# --------------------------------------------------------------------------


def test_hotspots_503_when_not_configured(client):
    response = client.get("/api/firms/hotspots")
    assert response.status_code == 503


def test_hotspots_422_on_invalid_hours(client, firms_configured):
    response = client.get("/api/firms/hotspots", params={"hours": 12})
    assert response.status_code == 422


@pytest.mark.parametrize("hours", [24, 48, 72])
def test_hotspots_accepts_valid_hours(client, firms_configured, monkeypatch, hours):
    _mock_httpx_get(monkeypatch, [_FakeResponse(_csv(_row())), _FakeResponse(_csv(_row()))])
    response = client.get("/api/firms/hotspots", params={"hours": hours})
    assert response.status_code == 200
    body = response.json()
    assert "updated_at" in body
    assert len(body["hotspots"]) == 1


# --------------------------------------------------------------------------
# CSV parsing details
# --------------------------------------------------------------------------


def test_parses_row_and_zero_pads_short_acq_time(client, firms_configured, monkeypatch):
    _mock_httpx_get(
        monkeypatch,
        [_FakeResponse(_csv(_row(acq_time="5"))), _FakeResponse(_csv(_row(acq_time="5")))],
    )
    response = client.get("/api/firms/hotspots")
    assert response.status_code == 200
    hotspots = response.json()["hotspots"]
    assert len(hotspots) == 1
    # acq_time "5" zero-padded to "0005" -> 00:05 UTC
    assert hotspots[0]["acquired_at"].endswith("T00:05:00+00:00".replace("+00:00", "Z")) or "T00:05:00Z" in hotspots[0]["acquired_at"]


@pytest.mark.parametrize(
    "confidence_raw,expected",
    [
        ("l", "low"),
        ("n", "nominal"),
        ("h", "high"),
        ("10", "low"),
        ("50", "nominal"),
        ("95", "high"),
    ],
)
def test_confidence_mapping_letter_and_numeric(client, firms_configured, monkeypatch, confidence_raw, expected):
    _mock_httpx_get(
        monkeypatch,
        [
            _FakeResponse(_csv(_row(confidence=confidence_raw))),
            _FakeResponse(_csv(_row(confidence=confidence_raw))),
        ],
    )
    response = client.get("/api/firms/hotspots")
    assert response.status_code == 200
    hotspots = response.json()["hotspots"]
    assert hotspots[0]["confidence"] == expected


def test_drops_rows_outside_salta_bbox(client, firms_configured, monkeypatch):
    outside = _row(lat=10.0, lon=10.0)  # far outside Salta
    inside = _row()
    _mock_httpx_get(
        monkeypatch,
        [_FakeResponse(_csv(outside, inside)), _FakeResponse(_csv(outside, inside))],
    )
    response = client.get("/api/firms/hotspots")
    assert response.status_code == 200
    hotspots = response.json()["hotspots"]
    assert len(hotspots) == 1
    assert hotspots[0]["latitude"] == IN_BBOX_LAT


def test_skips_unparseable_rows_without_crashing(client, firms_configured, monkeypatch):
    bad_row = "not,a,number,1.0,1.0,bad-date,bad-time,N,VIIRS,n,2.0,300.1,12.3,D"
    good_row = _row()
    _mock_httpx_get(
        monkeypatch,
        [_FakeResponse(_csv(bad_row, good_row)), _FakeResponse(_csv(bad_row, good_row))],
    )
    response = client.get("/api/firms/hotspots")
    assert response.status_code == 200
    hotspots = response.json()["hotspots"]
    assert len(hotspots) == 1


def test_hours_filters_out_old_hotspots(client, firms_configured, monkeypatch):
    old_date = (_now_utc() - dt.timedelta(hours=100)).strftime("%Y-%m-%d")
    recent = _row()
    old = _row(acq_date=old_date)
    _mock_httpx_get(
        monkeypatch,
        [_FakeResponse(_csv(recent, old)), _FakeResponse(_csv(recent, old))],
    )
    response = client.get("/api/firms/hotspots", params={"hours": 24})
    assert response.status_code == 200
    hotspots = response.json()["hotspots"]
    assert len(hotspots) == 1


def test_cross_source_dedup_by_id(client, firms_configured, monkeypatch):
    # Same lat/lon/acq_date/acq_time/satellite from both sources -> same id, deduped.
    same_row = _row(satellite="N")
    _mock_httpx_get(
        monkeypatch,
        [_FakeResponse(_csv(same_row)), _FakeResponse(_csv(same_row))],
    )
    response = client.get("/api/firms/hotspots")
    assert response.status_code == 200
    hotspots = response.json()["hotspots"]
    assert len(hotspots) == 1


# --------------------------------------------------------------------------
# Cache behavior
# --------------------------------------------------------------------------


def test_second_call_is_served_from_cache_no_upstream_call(client, firms_configured, monkeypatch):
    calls = _mock_httpx_get(
        monkeypatch,
        [_FakeResponse(_csv(_row())), _FakeResponse(_csv(_row()))],
    )
    r1 = client.get("/api/firms/hotspots")
    assert r1.status_code == 200
    calls_after_first = calls["n"]
    assert calls_after_first == 2  # one per configured source

    r2 = client.get("/api/firms/hotspots")
    assert r2.status_code == 200
    assert calls["n"] == calls_after_first  # no new upstream calls


def test_stale_cache_served_on_upstream_error(client, firms_configured, monkeypatch):
    # First call succeeds and populates cache.
    _mock_httpx_get(monkeypatch, [_FakeResponse(_csv(_row())), _FakeResponse(_csv(_row()))])
    r1 = client.get("/api/firms/hotspots")
    assert r1.status_code == 200

    # Force cache to be considered stale by clearing the fresh half only.
    from app.services.firms import firms_cache

    firms_cache._fresh.clear()

    # Now upstream fails entirely; should serve the stale copy instead of 502.
    _mock_httpx_get(monkeypatch, [httpx.ConnectError("boom"), httpx.ConnectError("boom")])
    r2 = client.get("/api/firms/hotspots")
    assert r2.status_code == 200
    assert len(r2.json()["hotspots"]) == 1


def test_502_when_upstream_fails_and_no_cache(client, firms_configured, monkeypatch):
    _mock_httpx_get(monkeypatch, [httpx.ConnectError("boom"), httpx.ConnectError("boom")])
    response = client.get("/api/firms/hotspots")
    assert response.status_code == 502
