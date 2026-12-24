import importlib
import sys

import pytest


@pytest.fixture
def api(monkeypatch):
    import renderer_api
    monkeypatch.setattr(renderer_api, "API_KEY", "test-renderer-key")
    return renderer_api


def test_renderer_catalog_requires_api_key(api, monkeypatch):
    monkeypatch.setattr(api, "API_KEY", "")
    response = api.app.test_client().get("/catalog")
    assert response.status_code == 401


def test_renderer_catalog_lists_customization_options(api):
    response = api.app.test_client().get(
        "/catalog", headers={"X-Renderer-Key": "test-renderer-key"}
    )
    assert response.status_code == 200
    payload = response.get_json()
    assert len(payload["surahs"]) == 114
    assert payload["max_ayahs_per_video"] == 5
    assert "ar.husary" in {item["id"] for item in payload["reciters"]}
    assert "midnight" in {item["id"] for item in payload["styles"]}


def test_custom_render_requires_surah_and_ayah_range(api):
    response = api.app.test_client().post(
        "/render",
        json={"surah": 2},
        headers={"X-Renderer-Key": "test-renderer-key"},
    )
    assert response.status_code == 400


def test_custom_render_rejects_non_integer_ayah(api):
    response = api.app.test_client().post(
        "/render",
        json={"surah": 2, "ayah_start": "1", "ayah_end": 2},
        headers={"X-Renderer-Key": "test-renderer-key"},
    )
    assert response.status_code == 400
