from django.core.cache import cache
from django.urls import reverse

import pytest

from blog import posts as posts_module


@pytest.fixture(autouse=True)
def clear_view_cache():
    cache.clear()
    yield
    cache.clear()


VALID = """---
title: "A shipped title"
author: shamash92
date: 2026-08-23
description: "A description."
---
Body text here.
"""


@pytest.fixture
def posts_dir(tmp_path, monkeypatch, settings):
    settings.DEBUG = False
    (tmp_path / "a-shipped-title.md").write_text(VALID)
    (tmp_path / "a-draft.md").write_text(
        VALID.replace("---\nBody", "draft: true\n---\nBody")
    )
    monkeypatch.setattr(posts_module, "POSTS_DIR", tmp_path)
    return tmp_path


def test_blog_list_and_detail_reading_journey(client, posts_dir):
    list_response = client.get("/blog/")
    assert list_response.status_code == 200
    assert b"A shipped title" in list_response.content
    assert b"a-draft" not in list_response.content

    detail_response = client.get("/blog/a-shipped-title/")
    assert detail_response.status_code == 200
    assert b"A shipped title" in detail_response.content
    assert b"@shamash92" in detail_response.content

    assert client.get("/blog/a-draft/").status_code == 404
    assert client.get("/blog/nope/").status_code == 404


def test_detail_renders_post_image_in_hero(client, posts_dir):
    path = posts_dir / "a-shipped-title.md"
    path.write_text(
        VALID.replace(
            "---\nBody",
            "image: blog/images/article.png\n---\nBody",
        )
    )

    response = client.get(reverse("blog:detail", args=["a-shipped-title"]))

    content = response.content.decode()
    image = '<img src="/static/blog/images/article.png" alt="" />'
    assert "blog-hero--with-image" in content
    assert image in content
    assert content.index(image) < content.index("<h1>A shipped title</h1>")


@pytest.mark.parametrize("exists", [True, False])
def test_list_survives_an_empty_or_missing_posts_directory(
    client, tmp_path, monkeypatch, settings, exists
):
    settings.DEBUG = False
    directory = tmp_path if exists else tmp_path / "does-not-exist"
    monkeypatch.setattr(posts_module, "POSTS_DIR", directory)

    response = client.get(reverse("blog:list"))

    assert response.status_code == 200
    assert b"No posts published yet" in response.content
