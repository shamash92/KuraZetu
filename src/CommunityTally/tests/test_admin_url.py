from django.core.exceptions import ImproperlyConfigured

import pytest

from CommunityTally.urls import resolve_admin_url_suffix


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("backend", "backend"),
        ("backend/", "backend"),
        ("/backend/", "backend"),
        ("  /secret/admin-panel/  ", "secret/admin-panel"),
    ],
)
def test_resolve_admin_url_suffix_strips_outer_slashes(raw, expected):
    assert resolve_admin_url_suffix(raw) == expected


@pytest.mark.parametrize("raw", [None, "", "   ", "/", "///", "admin", "/admin/"])
def test_resolve_admin_url_suffix_rejects_unset_or_honeypot_path(raw):
    with pytest.raises(ImproperlyConfigured):
        resolve_admin_url_suffix(raw)
