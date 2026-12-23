import os
import sys
from datetime import timedelta
from ipaddress import ip_network

from django.core.exceptions import ImproperlyConfigured

from decouple import Csv, config

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = config("SECRET_KEY")

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = config("DEBUG", default=False, cast=bool)

ALLOWED_HOSTS = config("ALLOWED_HOSTS", cast=Csv())
DEFAULT_SOCIAL_IMAGE = config(
    "DEFAULT_SOCIAL_IMAGE",
    default="blog/images/social-default.png",
)

INTERNAL_IPS = [
    "127.0.0.1",
]


DEFAULT_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",  # required for serving swagger ui's css/js files
    "django.contrib.sites",
    "django.contrib.sitemaps",
    "django.contrib.gis",
    "django.contrib.humanize",
]

THIRD_PARTY_APPS = [
    "axes",
    "corsheaders",
    "leaflet",
    "rest_framework",
    "knox",
    "rest_framework_gis",
    "crispy_forms",
    "crispy_tailwind",
    "drf_spectacular",
    "drf_spectacular_sidecar",
    "admin_honeypot",
    "django_otp",
    "django_otp.plugins.otp_totp",
    "django_tailwind_cli",
    "django_celery_results",
]

if DEBUG:
    THIRD_PARTY_APPS.append("django_browser_reload")

MY_APPS = [
    "accounts",
    "stations",
    "ui",
    "results",
    "historical",
    "blog",
    "specs",
    "live",
]

INSTALLED_APPS = DEFAULT_APPS + THIRD_PARTY_APPS + MY_APPS

SITE_ID = 1


CRISPY_ALLOWED_TEMPLATE_PACKS = "tailwind"
CRISPY_TEMPLATE_PACK = "tailwind"


AUTH_USER_MODEL = "accounts.User"

# The terms of use a new account accepts, saved on the account at signup.
# Change it with the "Last updated" date in templates/legal/base.html.
TERMS_VERSION = "2026-10-20"

# Numbers entered without a country code are read as Kenyan, so 0712345678 and
# 254712345678 both resolve to +254712345678. International numbers still work
# when written with their own prefix.
PHONENUMBER_DEFAULT_REGION = "KE"


MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django_otp.middleware.OTPMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "CommunityTally.logging_utils.request_id.RequestIDMiddleware",
    "axes.middleware.AxesMiddleware",
]

if DEBUG:
    MIDDLEWARE.append("django_browser_reload.middleware.BrowserReloadMiddleware")

ROOT_URLCONF = "CommunityTally.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [
            os.path.join(BASE_DIR, "templates"),
        ],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]


WSGI_APPLICATION = "CommunityTally.wsgi.application"


EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

LOGIN_REDIRECT_URL = "/"

CSRF_FAILURE_VIEW = "accounts.views.csrf_failure"


AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",
    # Axes checks lockouts; ModelBackend performs authentication.
    "django.contrib.auth.backends.ModelBackend",
]

# Password entry points share a counter for each normalized account and IP.
AXES_FAILURE_LIMIT = config("AXES_FAILURE_LIMIT", default=5, cast=int)
AXES_COOLOFF_TIME = timedelta(
    minutes=config("AXES_COOLOFF_MINUTES", default=15, cast=int)
)
# "username" is Axes' internal account key, not a User-model field.
AXES_LOCKOUT_PARAMETERS = [["username", "ip_address"]]
AXES_RESET_ON_SUCCESS = True
AXES_RESET_COOL_OFF_ON_FAILURE_DURING_LOCKOUT = False
AXES_USE_ATTEMPT_EXPIRATION = False
AXES_HANDLER = "accounts.auth_security.PrivateAxesHandler"
# Store a keyed hash of the normalized phone number as Axes' account key.
AXES_USERNAME_CALLABLE = "accounts.auth_security.account_reference"
AXES_CLIENT_IP_CALLABLE = "accounts.auth_security.client_ip"
AXES_LOCKOUT_CALLABLE = "accounts.auth_security.lockout_response"
# Success/failure history belongs in the bounded auth log, not a second DB log.
AXES_DISABLE_ACCESS_LOG = True
AXES_ENABLE_ACCESS_FAILURE_LOG = False
AXES_SENSITIVE_PARAMETERS = ["username", "phone_number", "ip_address"]
AUTH_TRUSTED_PROXY_NETWORKS = config(
    "AUTH_TRUSTED_PROXY_NETWORKS", default="", cast=Csv()
)
# Read this single-IP header only from a trusted immediate proxy.
AUTH_CLIENT_IP_HEADER = config("AUTH_CLIENT_IP_HEADER", default="")
if AXES_FAILURE_LIMIT < 1 or AXES_COOLOFF_TIME <= timedelta(0):
    raise ImproperlyConfigured("Axes failure limit and cool-off must be positive.")
for _network in AUTH_TRUSTED_PROXY_NETWORKS:
    ip_network(_network)
if AUTH_CLIENT_IP_HEADER and not AUTH_TRUSTED_PROXY_NETWORKS:
    raise ImproperlyConfigured(
        "An auth client IP header requires trusted proxy networks."
    )


AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"
    },
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]


LANGUAGE_CODE = "en-us"


USE_I18N = True

USE_L10N = True


DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


STATICFILES_DIRS = [
    os.path.join(BASE_DIR, "staticfiles"),
    os.path.join(BASE_DIR, "ui/static"),
    os.path.join(BASE_DIR, "assets"),
    # The component catalog from `pnpm build:storybook`, served at /components/.
    ("storybook", os.path.join(BASE_DIR, "ui/storybook-static")),
]

TAILWIND_CLI_VERSION = config("TAILWIND_CLI_VERSION", default="4.3.3")
TAILWIND_CLI_PATH = config(
    "TAILWIND_CLI_PATH", default=os.path.join(BASE_DIR, ".django_tailwind_cli")
)
TAILWIND_CLI_SRC_CSS = os.path.join(BASE_DIR, "assets", "css", "tailwind-input.css")


CORS_ALLOWED_ORIGINS = config("CORS_ALLOWED_ORIGINS", cast=Csv())


FILE_UPLOAD_HANDLERS = [
    "django.core.files.uploadhandler.MemoryFileUploadHandler",
    "django.core.files.uploadhandler.TemporaryFileUploadHandler",
]

SESSION_COOKIE_AGE = 3600

REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 100,
}

# Native app tokens. Use slides the expiry; the cap forces a password.
REST_KNOX = {
    "AUTH_HEADER_PREFIX": "Bearer",
    "TOKEN_TTL": timedelta(days=7),
    "AUTO_REFRESH": True,
    "AUTO_REFRESH_MAX_TTL": timedelta(days=30),
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Kura Zetu API - Kenyan Election Data & Results",
    "DESCRIPTION": "Comprehensive API for accessing Kenyan election data, including presidential, parliamentary, and local government results. Features real-time data, historical archives, and interactive documentation.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SWAGGER_UI_DIST": "SIDECAR",
    "SWAGGER_UI_FAVICON_HREF": "SIDECAR",
    "REDOC_DIST": "SIDECAR",
    "SWAGGER_UI_TEMPLATE": "drf_spectacular/swagger_ui.html",
    "REDOC_UI_TEMPLATE": "drf_spectacular/redoc.html",
    "CONTACT": {
        "name": "Kura Zetu Team",
        "url": "https://kurazetu.com",
    },
    "LICENSE": {
        "name": "MIT License",
        "url": "https://opensource.org/licenses/MIT",
    },
    "TAGS": [
        {
            "name": "stations",
            "description": "Geographic location data for counties, constituencies, and wards",
        },
        {"name": "results", "description": "Election results and party information"},
        {"name": "historical", "description": "Historical election data and archives"},
        {
            "name": "accounts",
            "description": "User authentication and account management",
        },
    ],
    "EXTERNAL_DOCS": {
        "description": "Find more information about Kenyan elections",
        "url": "https://kurazetu.readthedocs.io/",
    },
}

# Non-file request data is capped at 10 MB. Uploaded files above Django's
# 2.5 MB default spill to a temporary file instead of being held in memory.
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 2621440
DATA_UPLOAD_MAX_NUMBER_FIELDS = 1000


LEAFLET_CONFIG = {
    "DEFAULT_CENTER": (-0.966408, 37.048688),
    "DEFAULT_ZOOM": 20,
    "MIN_ZOOM": 4,
    "MAX_ZOOM": 23,
    "PLUGINS": {"forms": {"auto-include": True}},
    "TILES": [
        (
            "Google Maps Satellite",
            "https://mt{s}.google.com/vt/lyrs=s@207000000&hl=en&x={x}&y={y}&z={z}",
            {
                "type": "xyz",
                "ext": "png",
                "attribution": "Imagery &copy; Google",
                "subdomains": ["1", "2", "3", "4"],
            },
        ),
        (
            "Google Maps",
            "https://mt{s}.google.com/vt/lyrs=m@207000000&hl=en&x={x}&y={y}&z={z}",
            {
                "type": "xyz",
                "ext": "png",
                "attribution": "Map data &copy; Google",
                "subdomains": ["1", "2", "3", "4"],
            },
        ),
    ],
    "ATTRIBUTION_PREFIX": "&copy; <a href='https://kurazetu.readthedocs.io/'>Kura Zetu</a>",
}

# ── Polling center verification ─────────────────────────────────────────
# Location search: Nominatim is the default (free, no key). Google Places is
# used automatically when GOOGLE_MAPS_API_KEY is set.
GOOGLE_MAPS_API_KEY = config("GOOGLE_MAPS_API_KEY", default="")
NOMINATIM_USER_AGENT = config(
    "NOMINATIM_USER_AGENT", default="KuraZetu/1.0 (+https://kurazetu.com)"
)

# Consensus: a center auto-verifies once this many in-ward, in-cluster
# suggestions agree within CONSENSUS_RADIUS_M metres of the cluster centroid.
CONSENSUS_THRESHOLD = config("CONSENSUS_THRESHOLD", default=3, cast=int)
CONSENSUS_RADIUS_M = config("CONSENSUS_RADIUS_M", default=150, cast=int)

# ── Logging ─────────────────────────────────────────────────────────────
# Everything goes to stdout. Under systemd that means journald, which already
# owns rotation, retention and querying. A JSON file can sit beside the source
# too, so a person or agent can inspect runtime evidence and code together.
#
#   journalctl -u <unit> -f                     follow
#   journalctl -u <unit> --since "1 hour ago" -o json | jq 'select(.level=="ERROR")'
#
# Retention is a systemd concern, set in journald.conf. Keep it short: it
# bounds how much history a compromised or seized server can yield.
LOG_LEVEL = config("LOG_LEVEL", default="INFO")
DJANGO_LOG_LEVEL = config("DJANGO_LOG_LEVEL", default="INFO")

# Humans read the console format; the JSON format is for `journalctl -o json`
# and for the agent that reads it. Overridable so production can be debugged in
# a readable format without a code change.
LOG_FORMAT = config("LOG_FORMAT", default="console" if DEBUG else "json")

# A JSON file alongside stdout, for tools that want a path to tail rather than a
# journalctl call: the log-reading agent, and anything correlating application
# events with nginx access logs while chasing bad traffic. The tracked local
# template writes to logs/app.log under BASE_DIR, and .gitignore keeps it out
# of commits. Empty disables file logging.
#
# WatchedFileHandler, never RotatingFileHandler: it reopens the file when
# logrotate replaces the inode, so several Gunicorn workers can write to one
# file without losing lines. Rotation belongs to logrotate, not to the app —
# see .deploy/logrotate/kurazetu.conf and
# docs/how-to-guides/configure-log-rotation.md.
LOG_FILE = config("LOG_FILE", default="")

if LOG_FILE:
    if not os.path.isabs(LOG_FILE):
        LOG_FILE = os.path.join(BASE_DIR, LOG_FILE)

    # A logging destination must never stop the site from booting. Two things
    # go wrong on a real machine: the directory does not exist yet, which is
    # fixable here, and the path belongs to another user, which is not. The
    # first is created, the second falls back to the journal with a warning on
    # stderr. Either way the application starts.
    try:
        os.makedirs(os.path.dirname(os.path.abspath(LOG_FILE)), exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8"):
            pass
    except OSError as exc:
        sys.stderr.write(
            f"LOG_FILE={LOG_FILE!r} is not writable ({exc.strerror}); "
            f"logging to stdout only.\n"
        )
        LOG_FILE = ""

# See ../../../docs/explanations/logging-approach.md for why rotation,
# redaction, and destinations are set up this way.
LOGGING = {
    "version": 1,
    # Django and third-party libraries configure loggers at import time.
    # Disabling them here would silence warnings we want to see.
    "disable_existing_loggers": False,
    "filters": {
        "redaction": {
            "()": "CommunityTally.logging_utils.redaction.RedactionFilter",
        },
        "request_context": {
            "()": "CommunityTally.logging_utils.request_id.RequestContextFilter",
        },
    },
    "formatters": {
        "console": {
            "format": "%(asctime)s %(levelname)-8s %(name)-24s req=%(request_id)s user=%(user_id)s %(message)s",
            "datefmt": "%H:%M:%S",
        },
        "json": {
            "()": "CommunityTally.logging_utils.formatters.JSONFormatter",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "stream": "ext://sys.stdout",
            "formatter": LOG_FORMAT,
            # On the handler, not the loggers: a filter on a logger is skipped
            # when a child logger propagates a record up to it, which would let
            # unredacted records through.
            "filters": ["redaction", "request_context"],
        },
    },
    "root": {
        "level": LOG_LEVEL,
        "handlers": ["console"],
    },
    "loggers": {
        "django": {
            "level": DJANGO_LOG_LEVEL,
            "handlers": ["console"],
            "propagate": False,
        },
        # Every request Django refused: 4xx and 5xx, with the path. The first
        # place to look when traffic turns hostile, though nginx sees the
        # requests that never reached Django at all.
        "django.security": {
            "level": "INFO",
            "handlers": ["console"],
            "propagate": False,
        },
        # Every SQL statement at DEBUG. Left at INFO deliberately: it is
        # enormous, and query parameters can carry the data we redact.
        "django.db.backends": {
            "level": "INFO",
            "handlers": ["console"],
            "propagate": False,
        },
    },
}

# Wired after the fact so the handler list stays in one place: every logger
# gains the file, or none does.
if LOG_FILE:
    LOGGING["handlers"]["logfile"] = {
        "class": "logging.handlers.WatchedFileHandler",
        "filename": LOG_FILE,
        # Always JSON. A file exists to be parsed, not read over someone's
        # shoulder.
        "formatter": "json",
        "filters": ["redaction", "request_context"],
    }
    LOGGING["root"]["handlers"].append("logfile")
    for _logger in LOGGING["loggers"].values():
        _logger["handlers"].append("logfile")

# Auth records have their own JSON destination and do not propagate to app.log.
# They still reach stdout/journald, including when the file is unavailable.
AUTH_LOG_FILE = config("AUTH_LOG_FILE", default="logs/auth_logs.log")
if AUTH_LOG_FILE:
    if not os.path.isabs(AUTH_LOG_FILE):
        AUTH_LOG_FILE = os.path.join(BASE_DIR, AUTH_LOG_FILE)
    try:
        os.makedirs(os.path.dirname(AUTH_LOG_FILE), exist_ok=True)
        fd = os.open(AUTH_LOG_FILE, os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)
        os.close(fd)
    except OSError as exc:
        sys.stderr.write(
            f"AUTH_LOG_FILE is not writable ({exc.strerror}); "
            "auth logging to stdout only.\n"
        )
        AUTH_LOG_FILE = ""

LOGGING["handlers"]["auth_console"] = {
    "class": "logging.StreamHandler",
    "stream": "ext://sys.stdout",
    "formatter": "json",
    "filters": ["redaction", "request_context"],
}
LOGGING["loggers"]["accounts.security"] = {
    "level": "INFO",
    "handlers": ["auth_console"],
    "propagate": False,
}
if AUTH_LOG_FILE:
    LOGGING["handlers"]["auth_file"] = {
        "class": "logging.handlers.WatchedFileHandler",
        "filename": AUTH_LOG_FILE,
        "encoding": "utf-8",
        "formatter": "json",
        "filters": ["redaction", "request_context"],
    }
    LOGGING["loggers"]["accounts.security"]["handlers"].append("auth_file")

# One line per deleted account, kept forever (see
# .deploy/logrotate/kurazetu.conf). File only: journald does not keep records
# that long. Stdout is used only when the file cannot be written.
DELETE_ACCOUNT_LOG_FILE = config(
    "DELETE_ACCOUNT_LOG_FILE", default="logs/delete_account.log"
)
if DELETE_ACCOUNT_LOG_FILE:
    if not os.path.isabs(DELETE_ACCOUNT_LOG_FILE):
        DELETE_ACCOUNT_LOG_FILE = os.path.join(BASE_DIR, DELETE_ACCOUNT_LOG_FILE)
    try:
        os.makedirs(os.path.dirname(DELETE_ACCOUNT_LOG_FILE), exist_ok=True)
        fd = os.open(
            DELETE_ACCOUNT_LOG_FILE, os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600
        )
        os.close(fd)
    except OSError as exc:
        sys.stderr.write(
            f"DELETE_ACCOUNT_LOG_FILE is not writable ({exc.strerror}); "
            "account deletions logging to stdout only.\n"
        )
        DELETE_ACCOUNT_LOG_FILE = ""

if DELETE_ACCOUNT_LOG_FILE:
    LOGGING["handlers"]["delete_account_file"] = {
        "class": "logging.handlers.WatchedFileHandler",
        "filename": DELETE_ACCOUNT_LOG_FILE,
        "encoding": "utf-8",
        "formatter": "json",
        "filters": ["redaction", "request_context"],
    }
    _delete_account_handler = "delete_account_file"
else:
    _delete_account_handler = "auth_console"
LOGGING["loggers"]["accounts.deletion"] = {
    "level": "INFO",
    "handlers": [_delete_account_handler],
    "propagate": False,
}

# One line per finished machine check of a results form photo: what was
# checked, the outcome, and why. Never the photo, the reply, or the account.
AI_CHECKS_LOG_FILE = config("AI_CHECKS_LOG_FILE", default="logs/ai_checks.log")
if AI_CHECKS_LOG_FILE:
    if not os.path.isabs(AI_CHECKS_LOG_FILE):
        AI_CHECKS_LOG_FILE = os.path.join(BASE_DIR, AI_CHECKS_LOG_FILE)
    try:
        os.makedirs(os.path.dirname(AI_CHECKS_LOG_FILE), exist_ok=True)
        fd = os.open(AI_CHECKS_LOG_FILE, os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)
        os.close(fd)
    except OSError as exc:
        sys.stderr.write(
            f"AI_CHECKS_LOG_FILE is not writable ({exc.strerror}); "
            "machine checks logging to stdout only.\n"
        )
        AI_CHECKS_LOG_FILE = ""

LOGGING["loggers"]["results.ai_checks"] = {
    "level": "INFO",
    "handlers": ["auth_console"],
    "propagate": False,
}
if AI_CHECKS_LOG_FILE:
    LOGGING["handlers"]["ai_checks_file"] = {
        "class": "logging.handlers.WatchedFileHandler",
        "filename": AI_CHECKS_LOG_FILE,
        "encoding": "utf-8",
        "formatter": "json",
        "filters": ["redaction", "request_context"],
    }
    LOGGING["loggers"]["results.ai_checks"]["handlers"].append("ai_checks_file")

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    # Results form photos. Outside MEDIA_ROOT, so no URL serves them.
    "uploads": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
        "OPTIONS": {"location": os.path.join(BASE_DIR, "private_uploads")},
    },
}

RESULT_UPLOAD_MAX_PHOTO_BYTES = 15 * 1024 * 1024

# Stream outlier: a stream whose confirmed valid votes are more than this many
# times the largest other stream at its centre goes to reviewers. At 5, streams
# of 2, 4 and 310 send 310 (over 5 x 4 = 20); 50, 60 and 200 send nothing (under
# 5 x 60 = 300). It only queues a review: nothing is blocked, alerted or public.
STREAM_OUTLIER_FACTOR = config("STREAM_OUTLIER_FACTOR", default=5, cast=int)

# The link in a party's agent invitation SMS. It opens the invitation in the
# app when installed, and sign-in on the web otherwise.
AGENT_INVITATION_URL = config(
    "AGENT_INVITATION_URL", default="https://kurazetu.com/ui/invitation/"
)

# The machine reading of results form photos. Empty switches it off.
ANTHROPIC_API_KEY = config("ANTHROPIC_API_KEY", default="")
# The model that reads every photo, and the one tried when it fails.
READING_MODEL = config("READING_MODEL", default="claude-sonnet-5-5")
READING_FALLBACK_MODEL = config("READING_FALLBACK_MODEL", default="claude-opus-5-5")
# Calls to the provider per worker, in Celery's rate notation.
MACHINE_READING_RATE = config("MACHINE_READING_RATE", default="30/m")

# Background work, such as reading results form photos. Redis must keep its
# data on disk and never evict, or queued work is lost.
CELERY_BROKER_URL = config("REDIS_URL", default="redis://localhost:6379/0")
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
# Each job's state, timings and any crash show under Task results in the admin.
CELERY_RESULT_BACKEND = "django-db"
CELERY_RESULT_EXTENDED = True
CELERY_TASK_TRACK_STARTED = True

# Shared cache across web and Celery workers. Separate from the Celery Redis
# instance so cache entries can evict under memory pressure without dropping
# queued jobs. Blank falls back to per-process LocMemCache for local dev.
REDIS_CACHE_URL = config("REDIS_CACHE_URL", default="")
if REDIS_CACHE_URL:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": REDIS_CACHE_URL,
        }
    }
else:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        }
    }

RESULTS_TALLY_CACHE_TIMEOUT = config(
    "RESULTS_TALLY_CACHE_TIMEOUT", default=30, cast=int
)

# The shared Amazon IVS development channel. Only served while DEBUG is on.
AWS_IVS_INGEST_SERVER_URL = config("AWS_IVS_INGEST_SERVER_URL", default="")
AWS_IVS_STREAM_KEY = config("AWS_IVS_STREAM_KEY", default="")
AWS_IVS_PLAYBACK_URL = config("AWS_IVS_PLAYBACK_URL", default="")

# Most viewers one live stream may have at once, by the paying organisation's
# plan. The server stops handing out playback URLs at the limit.
LIVE_VIEWER_LIMITS = {"basic": 15, "standard": 200, "pro": 700}
LIVE_VIEWER_LIMIT_UPGRADED = 2000
LIVE_VIEWER_LIMIT_STAFF_TEST = 5
