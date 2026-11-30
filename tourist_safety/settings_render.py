"""
Render.com production settings for Tourist Safety Monitoring System.
Usage: set DJANGO_SETTINGS_MODULE=tourist_safety.settings_render
"""

import os
import dj_database_url
from .settings import *

# --- Core ---
DEBUG = False
SECRET_KEY = os.environ["SECRET_KEY"]  # Required; never fall back in prod

# Render provides the app URL automatically; also allow any .onrender.com domain
RENDER_EXTERNAL_HOSTNAME = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "")
ALLOWED_HOSTS_ENV = os.getenv("ALLOWED_HOSTS", "")
ALLOWED_HOSTS = (
    [h.strip() for h in ALLOWED_HOSTS_ENV.split(",") if h.strip()]
    or ([RENDER_EXTERNAL_HOSTNAME] if RENDER_EXTERNAL_HOSTNAME else ["localhost"])
)

# --- Database (Render PostgreSQL via DATABASE_URL) ---
DATABASES = {
    "default": dj_database_url.config(
        default=os.environ.get("DATABASE_URL", ""),
        conn_max_age=600,
        ssl_require=True,
    )
}

# --- Static files served by WhiteNoise ---
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",  # right after SecurityMiddleware
] + [
    m for m in MIDDLEWARE
    if m not in (
        "django.middleware.security.SecurityMiddleware",
        "whitenoise.middleware.WhiteNoiseMiddleware",
    )
]

STATICFILES_STORAGE = "whitenoise.storage.CompressedManifestStaticFilesStorage"

# --- Security ---
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")  # Render sits behind a proxy
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

# --- Email (optional — set via env vars if you add SMTP later) ---
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
