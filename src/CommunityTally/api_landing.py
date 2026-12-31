from django.shortcuts import render
from django.urls import reverse
from django.utils.html import json_script
from django.utils.safestring import mark_safe

from ui.views import DEFAULT_SOCIAL_IMAGE

WHY_CARDS = (
    {
        "title": "No PDF scraping",
        "copy": "Clean 2017 and 2022 JSON across every county, constituency, and ward.",
        "icon": "database",
    },
    {
        "title": "All six seats",
        "copy": "Presidential, Governor, Senator, Women Rep, MP, and MCA.",
        "icon": "ballot",
    },
    {
        "title": "Schools & maps",
        "copy": "GeoJSON boundaries and verified public school polling center pins.",
        "icon": "map",
    },
    {
        "title": "Open & auditable",
        "copy": "MIT-licensed, free to query, and backed by Form 34A receipts.",
        "icon": "shield",
    },
)

HISTORICAL_LINKS = (
    {
        "seat": "Presidential",
        "url_2017": "/api/historical/presidential/2017/47/",
        "url_2022": "/api/historical/presidential/2022/47/",
    },
    {
        "seat": "Governor",
        "url_2017": "/api/historical/governor/2017/47/",
        "url_2022": "/api/historical/governor/2022/47/",
    },
    {
        "seat": "Senator",
        "url_2017": "/api/historical/senator/2017/47/",
        "url_2022": "/api/historical/senator/2022/47/",
    },
    {
        "seat": "Women Representative",
        "url_2017": "/api/historical/women-rep/2017/47/",
        "url_2022": "/api/historical/women-rep/2022/47/",
    },
    {
        "seat": "MP",
        "url_2017": "/api/historical/mp/2017/274/",
        "url_2022": "/api/historical/mp/2022/274/",
    },
    {
        "seat": "MCA",
        "url_2017": "/api/historical/mca/2017/1366/",
        "url_2022": "/api/historical/mca/2022/1366/",
    },
)

ELECTIVE_SEATS = (
    "Presidential",
    "Governor",
    "Senator",
    "Women Representative",
    "MP",
    "MCA",
)

AUDIENCE_ITEMS = (
    ("Newsrooms", "Live election maps and 2017 vs. 2022 comparisons."),
    ("Civil society", "Independent Form 34A audits across wards."),
    ("Civic builders", "Polling-station finders on verified public school pins."),
    ("Researchers", "Clean JSON and GeoJSON across Kenyan election cycles."),
)

API_FAQ_ITEMS = (
    {
        "question": "Is the Kura Zetu Kenya election API free and open source?",
        "answer": "Yes. It is MIT-licensed and free for journalism, research, and civic tools.",
    },
    {
        "question": "Do I need an API key?",
        "answer": "No key is needed for historical 2017/2022 results, GeoJSON boundaries, or public school pins; live station tallies use session or Knox token auth.",
    },
    {
        "question": "Which elections and elective seats are covered?",
        "answer": "2017 and 2022 historical records plus 2027 parallel tallying for Presidential, Governor, Senator, Women Representative, MP, and MCA seats.",
    },
    {
        "question": "Does it include Kenyan public schools and polling station GPS pins?",
        "answer": "Yes. Most Kenyan polling centers are public schools, mapped as GeoJSON pins and verified through PinVerify254.",
    },
    {
        "question": "Is Kura Zetu an official IEBC election results API?",
        "answer": "No. Only the IEBC is legally mandated to tally and declare results; Kura Zetu is an independent citizen parallel tally.",
    },
)


def _json_ld_script(value):
    script = str(json_script(value))
    return mark_safe(
        script.replace(
            'type="application/json"',
            'type="application/ld+json"',
            1,
        )
    )


def _api_structured_data(api_url, home_url, rapidoc_url, terms_url):
    return {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Organization",
                "@id": f"{home_url}#organization",
                "name": "Kura Zetu",
                "alternateName": "KuraZetu",
                "url": home_url,
                "logo": DEFAULT_SOCIAL_IMAGE,
                "areaServed": {"@type": "Country", "name": "Kenya"},
                "sameAs": [
                    "https://github.com/shamash92/KuraZetu",
                    "https://docs.kurazetu.com/",
                    "https://x.com/shamash92_",
                ],
            },
            {
                "@type": "WebAPI",
                "@id": f"{api_url}#api",
                "name": "Kura Zetu Kenya Election API",
                "alternateName": "Kura Zetu Election Tallying API",
                "description": (
                    "Open-source Kenya election API for 2017 and 2022 historical "
                    "results, 2027 citizen parallel vote tallying across all six "
                    "elective seats, IEBC GeoJSON boundaries, polling stations, and "
                    "public school GPS pins."
                ),
                "url": api_url,
                "documentation": rapidoc_url,
                "termsOfService": terms_url,
                "license": "https://opensource.org/licenses/MIT",
                "isAccessibleForFree": True,
                "areaServed": {"@type": "Country", "name": "Kenya"},
                "provider": {"@id": f"{home_url}#organization"},
            },
            {
                "@type": "FAQPage",
                "@id": f"{api_url}#faq",
                "mainEntity": [
                    {
                        "@type": "Question",
                        "name": item["question"],
                        "acceptedAnswer": {
                            "@type": "Answer",
                            "text": item["answer"],
                        },
                    }
                    for item in API_FAQ_ITEMS
                ],
            },
        ],
    }


def api_landing_view(request):
    api_url = request.build_absolute_uri(reverse("api_landing"))
    home_url = request.build_absolute_uri(reverse("home"))
    rapidoc_url = request.build_absolute_uri(reverse("rapidoc"))
    terms_url = request.build_absolute_uri(reverse("terms"))

    return render(
        request,
        "landing/api.html",
        {
            "canonical_url": api_url,
            "social_image": DEFAULT_SOCIAL_IMAGE,
            "why_cards": WHY_CARDS,
            "historical_links": HISTORICAL_LINKS,
            "elective_seats": ELECTIVE_SEATS,
            "audience_items": AUDIENCE_ITEMS,
            "faq_items": API_FAQ_ITEMS,
            "structured_data_script": _json_ld_script(
                _api_structured_data(api_url, home_url, rapidoc_url, terms_url)
            ),
        },
    )
