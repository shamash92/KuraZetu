import json
import logging
import os
import threading

from django.core.cache import cache
from django.http import HttpResponse
from django.shortcuts import render

import requests
from decouple import config

BASE_DIR = os.path.dirname((os.path.dirname(os.path.abspath(__file__))))

logger = logging.getLogger(__name__)

MANIFEST_CACHE_KEY = "ui:js_bundle:v1"
MANIFEST_STALE_CACHE_KEY = "ui:js_bundle:v1:stale"
MANIFEST_CACHE_TTL = config("UI_MANIFEST_CACHE_TTL", default=300, cast=int)
MANIFEST_STALE_BACKOFF_TTL = 30
MANIFEST_FETCH_TIMEOUT = (2, 5)

_manifest_lock = threading.Lock()

BUNDLE_MISSING_MESSAGE = (
    "The frontend has not been built yet, so there is no webpack bundle to "
    "serve. Run `pnpm install && pnpm run dev` in src/ui, wait for a "
    "successful compile, then retry. See docs/tutorials/setup.md."
)


def _fetch_prod_bundle():
    s3_endpoint = config("S3_ENDPOINT_URL")
    url = f"{s3_endpoint}/static/ui/manifest.json"
    response = requests.get(url, timeout=MANIFEST_FETCH_TIMEOUT)
    if response.status_code != 200:
        raise RuntimeError(
            f"Error fetching manifest from S3: HTTP {response.status_code}"
        )
    manifest = response.json()
    return manifest["main.js"]


def _get_prod_js_bundle():
    cached = cache.get(MANIFEST_CACHE_KEY)
    if cached is not None:
        return cached

    with _manifest_lock:
        cached = cache.get(MANIFEST_CACHE_KEY)
        if cached is not None:
            return cached

        try:
            bundle = _fetch_prod_bundle()
        except Exception:
            stale = cache.get(MANIFEST_STALE_CACHE_KEY)
            if stale is not None:
                logger.warning(
                    "Failed to refresh UI manifest from S3; serving cached bundle",
                    exc_info=True,
                )
                cache.set(MANIFEST_CACHE_KEY, stale, timeout=MANIFEST_STALE_BACKOFF_TTL)
                return stale
            raise

        cache.set(MANIFEST_CACHE_KEY, bundle, timeout=MANIFEST_CACHE_TTL)
        cache.set(MANIFEST_STALE_CACHE_KEY, bundle, timeout=None)
        return bundle


def get_js_bundle():
    is_prod = config("IS_PROD", default=False, cast=bool)

    if not is_prod:
        url = os.path.join(BASE_DIR, "ui/static/ui/manifest.json")
        try:
            with open(url, "r") as f:
                manifest = json.load(f)
        except FileNotFoundError:
            # webpack has not run yet, so there is no bundle to serve.
            logger.warning("No manifest at %s. %s", url, BUNDLE_MISSING_MESSAGE)
            return None
        return manifest["main.js"]

    return _get_prod_js_bundle()


def react_view(request):
    js_bundle = get_js_bundle()

    if js_bundle is None:
        # Browsers get the styled page; curl, scripts and agents get plain text
        # they can read without parsing HTML.
        if "text/html" not in request.headers.get("Accept", ""):
            return HttpResponse(
                f"{BUNDLE_MISSING_MESSAGE}\n",
                content_type="text/plain; charset=utf-8",
                status=503,
            )
        return render(request, "ui/bundle_missing.html", status=503)

    return render(request, "ui/index.html", {"js_bundle": js_bundle})
