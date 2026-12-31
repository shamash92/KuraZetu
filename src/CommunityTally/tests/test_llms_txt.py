"""`/llms.txt` is the index a crawler reads when it cannot run JavaScript."""

from django.urls import reverse

DOCS = "https://docs.kurazetu.com"


def test_llms_txt_contract(client):
    # The convention is a fixed location; a crawler will not look elsewhere.
    assert reverse("llms_txt") == "/llms.txt"

    response = client.get("/llms.txt")
    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/plain")

    body = response.content.decode()
    assert body.startswith("# Kura Zetu\n")
    assert "\n> " in body
    assert f"{DOCS}/llms.txt" in body
    assert f"{DOCS}/llms-full.txt" in body
    assert "https://kurazetu.com/api/" in body
    assert "https://kurazetu.com/api/schema/yaml/" in body
    # These are Disallow-ed in robots.txt, so they must not be advertised.
    assert "kurazetu.com/api/results/" not in body
    assert "kurazetu.com/api/stations/" not in body
    assert "https://kurazetu.com/ui/brand/" in body

    # Unwrapped, so the assertions do not depend on where lines break.
    prose = " ".join(body.split())
    assert "not an official source of election results" in prose
    assert "Independent Electoral and Boundaries Commission" in prose
