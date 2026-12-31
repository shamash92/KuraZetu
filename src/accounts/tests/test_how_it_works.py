import json
import re

from django.urls import reverse


def test_visitors_find_the_page_and_read_how_a_form_is_checked(client):
    url = reverse("how_it_works")
    assert url == "/how-it-works/"
    for source in (reverse("home"), reverse("blog:list")):
        assert f'href="{url}"' in client.get(source).content.decode()
    assert f"https://kurazetu.com{url}" in client.get("/llms.txt").content.decode()

    response = client.get(url)

    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/html")
    content = response.content.decode()
    assert "Only the IEBC counts and declares official election results" in content
    for anchor in ("steps", "checks", "mismatch", "people", "stations", "faq"):
        assert f'id="{anchor}"' in content


def test_every_sample_form_is_stamped_as_fake(client):
    content = client.get(reverse("how_it_works")).content.decode()

    forms = re.findall(r'<figure class="hiw-form">.*?</figure>', content, re.DOTALL)
    assert forms
    for form in forms:
        assert "Fake form · Sample · Illustrative only" in form
        assert "FAKE SAMPLE" in form


def test_search_engines_get_the_metadata_and_structured_data(client):
    content = client.get(reverse("how_it_works")).content.decode()

    canonical = "http://testserver/how-it-works/"
    assert f'<link rel="canonical" href="{canonical}" />' in content
    assert f'<meta property="og:url" content="{canonical}" />' in content
    title = re.search(r"<title>(.*?)</title>", content).group(1)
    assert "Kenya" in title
    assert f'<meta property="og:title" content="{title}" />' in content
    assert f'<meta name="twitter:title" content="{title}" />' in content
    description = re.search(r'<meta name="description" content="(.*?)"', content)
    assert "Form 34A" in description.group(1)
    assert "2027" in description.group(1)

    script = re.search(
        r'<script type="application/ld\+json">(.*?)</script>', content, re.DOTALL
    )
    graph = {item["@type"]: item for item in json.loads(script.group(1))["@graph"]}
    assert set(graph) == {"WebPage", "BreadcrumbList", "HowTo", "FAQPage"}
    assert graph["WebPage"]["url"] == canonical
    # Search engines reject structured data that the page itself does not show.
    for step in graph["HowTo"]["step"]:
        assert f"<h3>{step['name']}</h3>" in content
    for item in graph["FAQPage"]["mainEntity"]:
        assert f"<summary>{item['name']}</summary>" in content
