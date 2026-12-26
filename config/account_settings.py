"""Phase 1 settings; activated by deployment integration."""
import os
from pathlib import Path
from ipaddress import ip_address

def bounded_int(name, default, minimum, maximum):
    value = int(os.environ.get(name, default))
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum}")
    return value

def trusted_proxy_addresses():
    addresses = set()
    for value in os.environ.get("PORTAL_LOGIN_TRUSTED_PROXIES", "").split(","):
        if value.strip():
            addr = ip_address(value.strip())
            if getattr(addr, "scope_id", None):
                raise ValueError("Trusted proxy must be an exact unscoped IP address")
            addresses.add(str(getattr(addr, "ipv4_mapped", None) or addr))
    return frozenset(addresses)

def account_settings():
    absolute = bounded_int("PORTAL_SESSION_MAX_SECONDS", 43200, 300, 86400)
    idle = bounded_int("PORTAL_SESSION_IDLE_SECONDS", 1800, 60, absolute)

    audit_key = os.environ.get("PORTAL_AUDIT_KEY", os.environ["DJANGO_SECRET_KEY"])
    if "PORTAL_AUDIT_KEY" in os.environ and len(audit_key) < 32:
        raise ValueError("PORTAL_AUDIT_KEY must be at least 32 characters")
    incident_minutes = {severity: bounded_int("PORTAL_INCIDENT_" + severity.upper() + "_MINUTES", default, 1, 10080)
                        for severity, default in (("critical", 15), ("high", 60), ("medium", 240), ("low", 1440))}
    if list(incident_minutes.values()) != sorted(incident_minutes.values()):
        raise ValueError("Incident response targets must increase from critical to low")
    return {
        "PORTAL_INCIDENT_RESPONSE_MINUTES": incident_minutes,
        "INSTALLED_APPS": [
            "django.contrib.auth", "django.contrib.contenttypes",
            "django.contrib.sessions", "django.contrib.messages", "config.catalog",
        ],
        "MIDDLEWARE": [
            "django.middleware.security.SecurityMiddleware",
            "django.contrib.sessions.middleware.SessionMiddleware",
            "django.middleware.common.CommonMiddleware",
            "django.middleware.csrf.CsrfViewMiddleware",
            "django.contrib.auth.middleware.AuthenticationMiddleware",
            "config.password_security.SessionDeadlineMiddleware",
            "config.mfa.MFAEnforcementMiddleware",
            "config.session_security.SessionRegistryMiddleware",
            "config.account_middleware.PasswordChangeRequiredMiddleware",
            "django.contrib.messages.middleware.MessageMiddleware",
            "django.middleware.clickjacking.XFrameOptionsMiddleware",
        ],
        "DATABASES": {"default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ["POSTGRES_DB"],
            "USER": os.environ["POSTGRES_USER"],
            "PASSWORD": os.environ["POSTGRES_PASSWORD"],
            "HOST": os.environ.get("POSTGRES_HOST", "db"),
            "PORT": "5432",
            "CONN_MAX_AGE": 60,
            "CONN_HEALTH_CHECKS": True,
        }},
        "AUTH_PASSWORD_VALIDATORS": [
            {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
            {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": bounded_int("PORTAL_PASSWORD_MIN_LENGTH", 12, 12, 64)}},
            {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
            {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
            {"NAME": "config.password_security.MaximumLengthValidator"},
        ],
        "PORTAL_AUDIT_KEY": audit_key,
        "PORTAL_LOGIN_ACCOUNT_LIMIT": bounded_int("PORTAL_LOGIN_ACCOUNT_LIMIT", 10, 3, 50),
        "PORTAL_LOGIN_IP_LIMIT": bounded_int("PORTAL_LOGIN_IP_LIMIT", 200, 10, 2000),
        "PORTAL_LOGIN_WINDOW_SECONDS": bounded_int("PORTAL_LOGIN_WINDOW_SECONDS", 900, 60, 3600),
        "PORTAL_LOGIN_TRUSTED_PROXIES": trusted_proxy_addresses(),
        "PORTAL_PASSWORD_HISTORY": bounded_int("PORTAL_PASSWORD_HISTORY", 5, 1, 10),
        "PORTAL_SESSION_IDLE_SECONDS": idle,
        "SESSION_COOKIE_AGE": absolute,
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_SECURE": True,
        "CSRF_COOKIE_SECURE": True,
        "SECURE_CONTENT_TYPE_NOSNIFF": True,
        "X_FRAME_OPTIONS": "DENY",
        "LOGIN_URL": "login",
        "TEMPLATES": [{
            "BACKEND": "django.template.backends.django.DjangoTemplates",
            "APP_DIRS": True,
            "DIRS": [Path(__file__).resolve().parent / "templates"],
            "OPTIONS": {"context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]},
        }],
    }
