import json
import logging

from django.core.cache import cache
from django.urls import reverse

import pytest
import requests

from ui import views


@pytest.fixture
def manifest(tmp_path, monkeypatch):

    def _write(contents):
        static_dir = tmp_path / "ui" / "static" / "ui"
        static_dir.mkdir(parents=True)
        (static_dir / "manifest.json").write_text(json.dumps(contents))

    monkeypatch.setattr(views, "BASE_DIR", str(tmp_path))
    return _write


@pytest.fixture
def prod_env(monkeypatch):
    cache.clear()

    def _config(key, default=None, cast=None):
        values = {
            "IS_PROD": True,
            "S3_ENDPOINT_URL": "https://cdn.example.test",
        }
        if key in values:
            return values[key]
        return default

    monkeypatch.setattr(views, "config", _config)
    yield
    cache.clear()


class TestGetJsBundle:
    def test_returns_the_hashed_bundle_path(self, manifest):
        manifest({"main.js": "/main.abc123.js"})

        assert views.get_js_bundle() == "/main.abc123.js"

    def test_caches_s3_manifest_across_renders_with_timeout(
        self, client, prod_env, monkeypatch
    ):
        calls = []

        class _OkResponse:
            status_code = 200

            def json(self):
                return {"main.js": "/main.prod123.js"}

        def fake_get(url, timeout=None):
            calls.append((url, timeout))
            return _OkResponse()

        monkeypatch.setattr(views.requests, "get", fake_get)

        for _ in range(10):
            response = client.get(reverse("react"), headers={"accept": "text/html"})
            assert response.status_code == 200
            assert "/main.prod123.js" in response.content.decode()

        assert calls == [
            (
                "https://cdn.example.test/static/ui/manifest.json",
                views.MANIFEST_FETCH_TIMEOUT,
            )
        ]

    def test_serves_stale_cached_bundle_when_s3_refresh_fails(
        self, client, prod_env, monkeypatch, caplog
    ):
        calls = 0

        class _OkResponse:
            status_code = 200

            def json(self):
                return {"main.js": "/main.prod123.js"}

        def ok_get(url, timeout=None):
            nonlocal calls
            calls += 1
            return _OkResponse()

        monkeypatch.setattr(views.requests, "get", ok_get)
        assert views.get_js_bundle() == "/main.prod123.js"

        # Expire the primary cache entry while keeping the stale copy.
        cache.delete(views.MANIFEST_CACHE_KEY)

        def failing_get(url, timeout=None):
            nonlocal calls
            calls += 1
            raise requests.Timeout("S3 timed out")

        monkeypatch.setattr(views.requests, "get", failing_get)
        with caplog.at_level(logging.WARNING, logger="ui.views"):
            first = client.get(reverse("react"), headers={"accept": "text/html"})
            second = client.get(reverse("react"), headers={"accept": "text/html"})

        assert first.status_code == 200
        assert second.status_code == 200
        assert "/main.prod123.js" in first.content.decode()
        # Backoff cache prevents hammering S3 on the second render.
        assert calls == 2
        assert "serving cached bundle" in caplog.text

    def test_raises_on_cold_start_s3_failure_when_no_stale_bundle_exists(
        self, prod_env, monkeypatch
    ):
        class _ErrResponse:
            status_code = 503

        monkeypatch.setattr(
            views.requests, "get", lambda url, timeout=None: _ErrResponse()
        )

        with pytest.raises(RuntimeError, match="HTTP 503"):
            views.get_js_bundle()


class TestReactView:
    def test_explains_itself_when_the_frontend_has_not_been_built(
        self, client, manifest, caplog
    ):
        # No manifest written: webpack has never run.
        with caplog.at_level(logging.WARNING, logger="ui.views"):
            response = client.get(reverse("react"), headers={"accept": "text/html"})

        assert response.status_code == 503
        body = response.content.decode()
        assert "pnpm install" in body
        assert "pnpm run dev" in body
        assert "One more step" in body
        assert "pnpm install && pnpm run dev" in caplog.text

    def test_answers_plain_text_to_clients_that_do_not_want_html(
        self, client, manifest
    ):
        # What curl, a script or an agent sends.
        response = client.get(reverse("react"), headers={"accept": "*/*"})

        assert response.status_code == 503
        assert response["Content-Type"].startswith("text/plain")

        body = response.content.decode()
        assert "pnpm install && pnpm run dev" in body
        assert "<html" not in body
