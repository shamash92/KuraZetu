import os

from decouple import config

from CommunityTally.settings.base import *
from CommunityTally.settings.otp_settings import *

SECRET_KEY = "!8ytp74y4!l5x%rw6*mx4fmuzi&o14v$_x&^))$jyajl6py356"
DATABASES = {
    "default": {
        "ENGINE": "django.contrib.gis.db.backends.postgis",
        "NAME": "kurazetu_test_db",
        "USER": "test_admin",
        "HOST": "localhost",
        "PASSWORD": "kurazetu_password",
        "PORT": "5432",
    }
}


MEDIA_URL = "/media/"
MEDIA_ROOT = os.path.join(BASE_DIR, "media")

STATIC_URL = "/static/"


HOST_SCHEME = "http://"
SECURE_PROXY_SSL_HEADER = None
SECURE_SSL_REDIRECT = False
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
SECURE_HSTS_SECONDS = None
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_FRAME_DENY = False


IS_TESTING = True

# Tests never send real SMS, even if a developer has opted into it locally.
OTP_SMS_BACKEND = "fake"

# Keep unit tests offline and isolated from any local Redis cache.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    }
}
