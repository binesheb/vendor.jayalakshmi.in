import os

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    raise RuntimeError("DJANGO_SECRET_KEY is required")
DEBUG = False
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,vendor.jayalakshmi.in").split(",")
ROOT_URLCONF = "config.urls"
INSTALLED_APPS = []
MIDDLEWARE = ["django.middleware.security.SecurityMiddleware", "django.middleware.common.CommonMiddleware"]
DATABASES = {}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Preserve the existing stateless preview until deployment integration is ready.
if os.environ.get("PORTAL_ENABLE_ACCOUNTS", "0") == "1":
    from config.account_settings import account_settings

    globals().update(account_settings())
    CSRF_TRUSTED_ORIGINS = ["https://vendor.jayalakshmi.in"]
    # Enable only when the trusted reverse proxy strips incoming forwarded headers.
    if os.environ.get("PORTAL_TRUST_PROXY", "0") == "1":
        SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    USE_TZ = True
    TIME_ZONE = "Asia/Kolkata"
    SESSION_COOKIE_AGE = 60 * 60 * 12
    SESSION_EXPIRE_AT_BROWSER_CLOSE = False
