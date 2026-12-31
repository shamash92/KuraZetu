from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth.models import User
from django.contrib.sitemaps.views import sitemap
from django.core.exceptions import ImproperlyConfigured
from django.urls import include, path, re_path
from django.views.generic import TemplateView

from decouple import config
from django_otp.admin import OTPAdminSite
from django_otp.plugins.otp_totp.admin import TOTPDeviceAdmin
from django_otp.plugins.otp_totp.models import TOTPDevice
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)
from rest_framework import permissions

from accounts.views import home_view
from blog.sitemaps import BlogSitemap, StaticViewSitemap
from CommunityTally.api_landing import api_landing_view
from CommunityTally.schema_views import SpectacularRapiDocView
from ui.views import react_view

admin.site.site_header = "Kura Zetu Admin"
admin.site.site_title = "Kura Zetu Admin Portal"
admin.site.index_title = "Welcome to the Kura Zetu Admin"

if not settings.DEBUG:
    from django_otp.admin import OTPAdminSite

    admin.site.__class__ = OTPAdminSite


def resolve_admin_url_suffix(raw_value):
    suffix = (raw_value or "").strip().strip("/")
    if not suffix or suffix == "admin":
        raise ImproperlyConfigured(
            "ADMIN_URL_SUFFIX must be set to a non-empty path other than 'admin'."
        )
    return suffix


admin_url_suffix = resolve_admin_url_suffix(config("ADMIN_URL_SUFFIX", default=""))
urlpatterns = [
    path(f"{admin_url_suffix}/", admin.site.urls),
    path("admin/", include("admin_honeypot.urls")),
    path(
        "sitemap.xml",
        sitemap,
        {"sitemaps": {"static": StaticViewSitemap, "blog": BlogSitemap}},
        name="sitemap",
    ),
    path(
        "robots.txt",
        TemplateView.as_view(template_name="robots.txt", content_type="text/plain"),
    ),
    path(
        "llms.txt",
        TemplateView.as_view(template_name="llms.txt", content_type="text/plain"),
        name="llms_txt",
    ),
    path("api/", api_landing_view, name="api_landing"),
    path("api/schema/yaml/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/schema/swagger/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger",
    ),
    path(
        "api/schema/redoc/",
        SpectacularRedocView.as_view(url_name="schema"),
        name="redoc",
    ),
    path(
        "api/schema/rapidoc/",
        SpectacularRapiDocView.as_view(url_name="schema"),
        name="rapidoc",
    ),
    path("api-auth/", include("rest_framework.urls")),
    path("api/stations/", include("stations.api.urls")),
    path("accounts/", include("accounts.urls")),
    path("api/accounts/", include("accounts.api.urls")),
    path("api/results/", include("results.api.urls")),
    path("api/historical/", include("historical.api.urls")),
    path("api/specs/", include("specs.api.urls")),
    path("api/live/", include("live.api.urls")),
    path("blog/", include("blog.urls")),
    path(
        "legal/terms/",
        TemplateView.as_view(template_name="legal/terms.html"),
        name="terms",
    ),
    path(
        "legal/privacy/",
        TemplateView.as_view(template_name="legal/privacy.html"),
        name="privacy",
    ),
    path(
        "components/",
        TemplateView.as_view(template_name="components.html"),
        name="components",
    ),
    path("", home_view, name="home"),
    re_path(r"^ui/.*", react_view, name="react"),
]

if settings.DEBUG:
    urlpatterns += [path("__reload__/", include("django_browser_reload.urls"))]
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
