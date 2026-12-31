import json
import re

from django.urls import reverse

import pytest

from ui.views import DEFAULT_SOCIAL_IMAGE


def _extract_json_ld(html):
    match = re.search(
        r'<script type="application/ld\+json">(.*?)</script>',
        html,
        re.DOTALL,
    )
    assert match is not None
    return json.loads(match.group(1))


def test_api_landing_page_renders_core_sections_links_and_seo(client):
    assert reverse("api_landing") == "/api/"

    response = client.get("/api/")

    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/html")
    html = response.content.decode()

    # SEO metadata and social image
    assert "Kenya Election API" in html
    assert '<link rel="canonical" href="http://testserver/api/" />' in html
    assert f'<meta property="og:image" content="{DEFAULT_SOCIAL_IMAGE}" />' in html
    assert f'<meta name="twitter:image" content="{DEFAULT_SOCIAL_IMAGE}" />' in html

    # Interactive explorer and OpenAPI schema links
    for name in ("rapidoc", "swagger", "redoc", "schema"):
        assert f'href="{reverse(name)}"' in html

    # 2017 & 2022 historical links across all six seats
    for path in (
        "/api/historical/presidential/2017/47/",
        "/api/historical/presidential/2022/47/",
        "/api/historical/governor/2017/47/",
        "/api/historical/governor/2022/47/",
        "/api/historical/senator/2017/47/",
        "/api/historical/senator/2022/47/",
        "/api/historical/women-rep/2017/47/",
        "/api/historical/women-rep/2022/47/",
        "/api/historical/mp/2017/274/",
        "/api/historical/mp/2022/274/",
        "/api/historical/mca/2017/1366/",
        "/api/historical/mca/2022/1366/",
    ):
        assert f'href="{path}"' in html

    # All six elective seats and live results deep link
    for seat in (
        "Presidential",
        "Governor",
        "Senator",
        "Women Representative",
        "MP",
        "MCA",
    ):
        assert seat in html
    assert "#get-/api/results/total-votes/presidential/" in html

    # Public schools, polling stations, and GeoJSON geography
    assert "Public schools" in html
    assert "PinVerify254" in html
    assert 'href="/api/stations/counties/boundaries/"' in html
    assert 'href="/api/stations/wards/1366/polling-centers/pins/"' in html

    # Concise FAQ accordion and JSON-LD (WebAPI + FAQPage)
    assert '<details class="kz-faq-item"' in html
    graph = _extract_json_ld(html)["@graph"]
    by_type = {node["@type"]: node for node in graph}
    assert by_type["WebAPI"]["url"] == "http://testserver/api/"
    assert by_type["WebAPI"]["documentation"] == "http://testserver/api/schema/rapidoc/"
    faq_entities = by_type["FAQPage"]["mainEntity"]
    assert len(faq_entities) >= 5
    assert any("IEBC" in item["acceptedAnswer"]["text"] for item in faq_entities)


def test_api_indexing_signals_and_internal_links_point_to_api_landing(client):
    robots = client.get("/robots.txt").content.decode()
    assert "Allow: /api/" in robots
    for disallowed in (
        "Disallow: /api/stations/",
        "Disallow: /api/accounts/",
        "Disallow: /api/results/",
        "Disallow: /api/historical/",
    ):
        assert disallowed in robots

    home_html = client.get(reverse("home")).content.decode()
    assert 'href="/api/"' in home_html
    assert 'href="/api/schema/swagger/"' not in home_html

    rapidoc_html = client.get(reverse("rapidoc")).content.decode()
    assert 'href="/api/"' in rapidoc_html
    assert DEFAULT_SOCIAL_IMAGE in rapidoc_html


@pytest.mark.parametrize("url_name", ["swagger", "redoc"])
def test_alternate_schema_explorers_use_social_image_and_noindex(client, url_name):
    response = client.get(reverse(url_name))

    assert response.status_code == 200
    html = response.content.decode()
    assert '<meta name="robots" content="noindex, follow">' in html
    assert DEFAULT_SOCIAL_IMAGE in html
    assert "https://kurazetu.com/static/images/logo.png" not in html
