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


DEFAULT_SOCIAL_IMAGE = (
    "https://kurazetu.s3.eu-west-1.amazonaws.com/static/images/social/social-site.png"
)
PINVERIFY_SOCIAL_IMAGE = (
    "https://kurazetu.s3.eu-west-1.amazonaws.com/static/images/logo/pinVerify254ogp.png"
)

DEFAULT_PAGE_META = {
    "title": "Kura Zetu — Open-Source Parallel Tally for Kenyan Elections",
    "heading": "Kura Zetu",
    "description": (
        "Kura Zetu is an open-source, non-partisan parallel vote tallying platform "
        "for Kenya. Track and verify polling-station Form 34A results."
    ),
    "og_image": DEFAULT_SOCIAL_IMAGE,
    "og_image_alt": "Kura Zetu — protect the vote, station by station",
}

BRAND_SECTION_LABELS = {
    "logo": "Logo",
    "colour": "Colour",
    "schemes": "Schemes",
    "type": "Typography",
    "patterns": "Patterns",
    "screens": "Screens",
    "posts": "Social Posts",
    "slides": "Slides",
    "volunteers": "Volunteers",
    "agents": "Agents",
    "caps": "Caps and Apparel",
    "downloads": "Brand Downloads",
}

ROUTE_META_EXACT = {
    "/ui/game/": {
        "title": "PinVerify254 — Map Kenya's Polling Centers | Kura Zetu",
        "heading": "PinVerify254 — Map Kenya's Polling Centers",
        "description": (
            "Help place and verify Kenya's 46,000+ polling centers on the map. "
            "Three matching citizen pins verify a polling center's GPS location."
        ),
        "og_image": PINVERIFY_SOCIAL_IMAGE,
        "og_image_alt": "PinVerify254 polling center verification map by Kura Zetu",
    },
    "/ui/download-apk/": {
        "title": "Download Kura Zetu for Android — Form 34A Tallying App",
        "heading": "Download Kura Zetu for Android",
        "description": (
            "Install the open-source Kura Zetu Android app to photograph signed "
            "Form 34A result sheets, verify counts, and map polling stations in Kenya."
        ),
        "og_image": DEFAULT_SOCIAL_IMAGE,
        "og_image_alt": "Kura Zetu Android app for citizen election monitoring",
    },
    "/ui/brand/": {
        "title": "Brand Guidelines — Kura Zetu",
        "heading": "Kura Zetu Brand Guidelines",
        "description": (
            "Official logos, colours, typography, social templates, volunteer kits, "
            "and downloadable assets for Kura Zetu."
        ),
        "og_image": DEFAULT_SOCIAL_IMAGE,
        "og_image_alt": "Kura Zetu brand guidelines",
    },
    "/ui/specs/": {
        "title": "Specifications Library — Kura Zetu",
        "heading": "Kura Zetu Specifications Library",
        "description": (
            "Technical and product specifications documenting how Kura Zetu verifies "
            "polling centers, Form 34A uploads, and citizen tallies."
        ),
        "og_image": DEFAULT_SOCIAL_IMAGE,
        "og_image_alt": "Kura Zetu specifications",
    },
    "/ui/signup/": {
        "title": "Sign Up as a Virtual Agent — Kura Zetu",
        "heading": "Become a Kura Zetu Virtual Agent",
        "description": (
            "Register with your phone number to verify polling-station locations and "
            "upload signed Form 34A results in Kenya."
        ),
        "og_image": DEFAULT_SOCIAL_IMAGE,
        "og_image_alt": "Sign up for Kura Zetu",
    },
}


def _page_meta_for_path(path):
    normalized = path if path.endswith("/") else f"{path}/"
    if normalized in ROUTE_META_EXACT:
        return ROUTE_META_EXACT[normalized]
    if normalized.startswith("/ui/brand/"):
        slug = normalized.removeprefix("/ui/brand/").strip("/")
        label = BRAND_SECTION_LABELS.get(slug)
        if label:
            return {
                "title": f"{label} — Brand Guidelines — Kura Zetu",
                "heading": f"Kura Zetu Brand: {label}",
                "description": (
                    f"{label} guidelines, usage specifications, and assets for the "
                    "Kura Zetu open-source civic-tech platform."
                ),
                "og_image": DEFAULT_SOCIAL_IMAGE,
                "og_image_alt": f"Kura Zetu brand guidelines — {label}",
                "noindex": True,
            }
    if normalized.startswith("/ui/specs/"):
        return ROUTE_META_EXACT["/ui/specs/"]
    return DEFAULT_PAGE_META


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

    canonical_url = f"{request.scheme}://{request.get_host()}{request.path}"
    page_meta = _page_meta_for_path(request.path)
    return render(
        request,
        "ui/index.html",
        {
            "js_bundle": js_bundle,
            "canonical_url": canonical_url,
            "page_meta": page_meta,
        },
    )
