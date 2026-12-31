import json
import re
import xml.etree.ElementTree as ElementTree
from types import SimpleNamespace

from django.contrib.staticfiles import finders
from django.core.cache import cache
from django.urls import reverse

import pytest
from hypothesis import HealthCheck, given
from hypothesis import settings as hypothesis_settings
from hypothesis import strategies as st

from blog import posts as posts_module

VALID = """---
title: "A shipped title"
author: shamash92
date: 2026-08-23
description: "A description."
---
Body text here.
"""


@pytest.fixture(autouse=True)
def clear_view_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def posts_dir(tmp_path, monkeypatch, settings):
    settings.DEBUG = False
    (tmp_path / "a-shipped-title.md").write_text(VALID)
    (tmp_path / "a-draft.md").write_text(
        VALID.replace("---\nBody", "draft: true\n---\nBody")
    )
    monkeypatch.setattr(posts_module, "POSTS_DIR", tmp_path)
    return tmp_path


@pytest.fixture
def current_site(monkeypatch):
    site = SimpleNamespace(domain="kurazetu.test", name="Kura Zetu")
    monkeypatch.setattr(
        "django.contrib.sitemaps.views.get_current_site", lambda _: site
    )
    monkeypatch.setattr(
        "django.contrib.syndication.views.get_current_site", lambda _: site
    )
    return site


def xml_locations(response):
    root = ElementTree.fromstring(response.content)
    return {
        node.text
        for node in root.findall(".//{http://www.sitemaps.org/schemas/sitemap/0.9}loc")
    }


def test_sitemap_preserves_static_urls_and_lists_only_published_posts(
    client, posts_dir, current_site
):
    response = client.get(reverse("sitemap"))

    assert response.status_code == 200
    locations = xml_locations(response)
    assert "https://kurazetu.test/" in locations
    assert "https://kurazetu.test/api/" in locations
    assert "https://kurazetu.test/api/schema/rapidoc/" in locations
    assert "https://kurazetu.test/api/schema/swagger/" not in locations
    assert "https://kurazetu.test/api/schema/redoc/" not in locations
    root = ElementTree.fromstring(response.content)
    ns = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
    priorities = {
        url.findtext(f"{ns}loc"): url.findtext(f"{ns}priority")
        for url in root.findall(f"{ns}url")
    }
    assert priorities["https://kurazetu.test/api/"] == "0.9"
    brand_urls = {url for url in locations if "/ui/brand/" in url}
    assert brand_urls == {"https://kurazetu.test/ui/brand/"}
    assert "https://kurazetu.test/ui/game/" in locations
    assert "https://kurazetu.test/components/" in locations
    assert "https://kurazetu.test/ui/specs/" in locations
    assert "https://kurazetu.test/legal/terms/" in locations
    assert "https://kurazetu.test/legal/privacy/" in locations
    assert "https://kurazetu.test/blog/" in locations
    assert "https://kurazetu.test/blog/a-shipped-title/" in locations
    assert "https://kurazetu.test/blog/a-draft/" not in locations
    assert "https://kurazetu.test/accounts/login/" not in locations
    assert "https://kurazetu.test/accounts/ui/signup/" not in locations


@pytest.mark.parametrize(
    ("path", "hidden"),
    [("/ui/brand/", False), ("/ui/brand/type/", True), ("/ui/game/", False)],
)
def test_only_brand_sub_pages_are_hidden_from_search(client, monkeypatch, path, hidden):
    monkeypatch.setattr("ui.views.get_js_bundle", lambda: "main.js")

    response = client.get(path)

    assert response.status_code == 200
    assert (b'<meta name="robots" content="noindex" />' in response.content) is hidden


def test_feed_is_valid_xml_and_lists_only_published_posts(
    client, posts_dir, current_site
):
    response = client.get(reverse("blog:feed"))

    assert response.status_code == 200
    root = ElementTree.fromstring(response.content)
    assert root.tag == "rss"
    assert root.attrib["version"] == "2.0"
    titles = [node.text for node in root.findall("./channel/item/title")]
    assert titles == ["A shipped title"]


def test_detail_has_social_canonical_json_ld_and_feed_discovery(client, posts_dir):
    list_response = client.get(reverse("blog:list"))
    assert (
        '<link rel="alternate" type="application/rss+xml" '
        'title="Kura Zetu Blog" href="/blog/feed.xml" />'
    ) in list_response.content.decode()

    response = client.get(reverse("blog:detail", args=["a-shipped-title"]))

    assert response.status_code == 200
    content = response.content.decode()
    canonical = "http://testserver/blog/a-shipped-title/"
    assert f'<link rel="canonical" href="{canonical}" />' in content
    assert '<meta property="og:type" content="article" />' in content
    assert f'<meta property="og:url" content="{canonical}" />' in content
    assert '<meta property="article:published_time" content="2026-08-23" />' in content
    assert '<meta name="twitter:card" content="summary_large_image" />' in content
    assert f'<meta name="twitter:url" content="{canonical}" />' in content
    assert '<meta property="og:type" content="website" />' not in content

    match = re.search(r'<script type="application/ld\+json">(.*?)</script>', content)
    assert match is not None
    article = json.loads(match.group(1))
    assert article["@type"] == "Article"
    assert article["headline"] == "A shipped title"
    assert article["datePublished"] == "2026-08-23"
    assert article["author"]["name"] == "shamash92"
    assert article["mainEntityOfPage"]["@id"] == canonical


@pytest.mark.parametrize(
    "frontmatter_extra, default_social_image, expected_og_image",
    [
        (
            "image: blog/card.png\n",
            None,
            "http://testserver/static/blog/card.png",
        ),
        (
            "image: blog/hero.png\nsocial_image: blog/social-card.png\n",
            None,
            "http://testserver/static/blog/social-card.png",
        ),
        (
            "",
            "https://cdn.example.test/blog/card.png",
            "https://cdn.example.test/blog/card.png",
        ),
        (
            "",
            "blog/images/social-default.png",
            "http://testserver/static/blog/images/social-default.png",
        ),
    ],
)
def test_detail_selects_og_image(
    client,
    posts_dir,
    settings,
    frontmatter_extra,
    default_social_image,
    expected_og_image,
):
    if default_social_image is not None:
        settings.DEFAULT_SOCIAL_IMAGE = default_social_image
    if frontmatter_extra:
        path = posts_dir / "a-shipped-title.md"
        path.write_text(VALID.replace("---\nBody", f"{frontmatter_extra}---\nBody"))

    response = client.get(reverse("blog:detail", args=["a-shipped-title"]))

    assert (
        f'<meta property="og:image" content="{expected_og_image}" />'
        in response.content.decode()
    )


def test_default_social_image_exists(settings):
    assert finders.find(settings.DEFAULT_SOCIAL_IMAGE) is not None


def test_detail_shows_and_exposes_updated_date(client, posts_dir):
    path = posts_dir / "a-shipped-title.md"
    path.write_text(
        VALID.replace("date: 2026-08-23", "date: 2026-08-23\nupdated: 2026-08-24")
    )

    response = client.get(reverse("blog:detail", args=["a-shipped-title"]))

    content = response.content.decode()
    assert 'Updated <time datetime="2026-08-24">24 Aug 2026</time>' in content
    assert '<meta property="article:modified_time" content="2026-08-24" />' in content
    match = re.search(r'<script type="application/ld\+json">(.*?)</script>', content)
    assert match is not None
    assert json.loads(match.group(1))["dateModified"] == "2026-08-24"


@hypothesis_settings(
    max_examples=25,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(
    before=st.text(
        alphabet=st.characters(
            min_codepoint=32,
            max_codepoint=126,
            blacklist_characters='"\\',
        ),
        max_size=16,
    ),
    after=st.text(
        alphabet=st.characters(
            min_codepoint=32,
            max_codepoint=126,
            blacklist_characters='"\\',
        ),
        max_size=16,
    ),
)
def test_article_json_ld_escapes_script_closing_tags(client, posts_dir, before, after):
    cache.clear()
    title = f"{before}</script>{after}"
    path = posts_dir / "a-shipped-title.md"
    path.write_text(
        VALID.replace('"A shipped title"', json.dumps(title, ensure_ascii=False))
    )

    response = client.get(reverse("blog:detail", args=["a-shipped-title"]))

    content = response.content.decode()
    match = re.search(
        r'<script type="application/ld\+json">(.*?)</script>',
        content,
        re.DOTALL,
    )
    assert match is not None
    raw_json = match.group(1)
    assert "</script>" not in raw_json.lower()
    assert json.loads(raw_json)["headline"] == title
