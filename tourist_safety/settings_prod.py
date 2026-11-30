"""
Production settings for Tourist Safety Monitoring and Incident Response System.
Usage:
    set DJANGO_SETTINGS_MODULE=tourist_safety.settings_prod
"""

import os
from .settings import *

DEBUG = False

# Ensure strict ALLOWED_HOSTS in production
allowed_hosts_str = os.getenv("ALLOWED_HOSTS", "")
if not allowed_hosts_str:
    raise ValueError("ALLOWED_HOSTS environment variable must be configured when running in production.")
ALLOWED_HOSTS = [h.strip() for h in allowed_hosts_str.split(",") if h.strip()]

# HTTPS and Cookie Security Settings
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = os.getenv("SECURE_SSL_REDIRECT", "True").lower() in ("true", "1", "yes")

# HTTP Strict Transport Security (HSTS)
SECURE_HSTS_SECONDS = 31536000  # 1 year
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True

# Browser Protection Headers
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

# Static files storage for production
# If WhiteNoise is installed, it can be added to MIDDLEWARE
