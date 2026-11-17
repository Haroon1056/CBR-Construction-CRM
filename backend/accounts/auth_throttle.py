"""CBR Module 0.7B: cache-backed abuse controls on existing auth endpoints.

Install as Django middleware AFTER AuthenticationMiddleware. These controls are
independent of business-role authorization and never modify User/Membership.
Use a shared atomic cache (Redis/Memcached) before deploying multiple workers.
"""

import hashlib
import hmac
import json
import logging

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import RequestDataTooBig
from django.http.request import RawPostDataException
from django.http import JsonResponse

logger = logging.getLogger(__name__)

# Number of events permitted in each fixed TTL window. Failed-auth counts are
# only incremented for the status codes specified below. Do not confuse this
# with a permanent account lockout; failures naturally expire.
LIMITS = {
    "login_ip": (30, 15 * 60),
    "login_ip_email": (6, 15 * 60),
    "login_email": (20, 15 * 60),
    "google_ip": (12, 15 * 60),
    "link_ip": (10, 15 * 60),
    "reset_ip": (10, 15 * 60),
    "forgot_ip": (30, 60 * 60),
}

PATHS = {
    "/api/auth/login/": "login",
    "/api/auth/google/": "google",
    "/api/auth/google/link/": "link",
    "/api/auth/password/reset/": "reset",
    "/api/auth/password/forgot/": "forgot",
}

# Do not count transient service failures (503). Only outcomes attributable to
# invalid/malformed authentication or token inputs count against the caller.
FAILURE_STATUSES = {
    "login": frozenset({400, 401}),
    "google": frozenset({400, 401, 409}),
    "link": frozenset({400, 401, 403, 409}),
    "reset": frozenset({400}),
}


def _digest(value):
    # Secret-key HMAC keeps plain email addresses and IPs out of cache keys.
    return hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        str(value).encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def _client_ip(request):
    # Deliberately ignore untrusted X-Forwarded-For headers. Behind a trusted
    # proxy, configure the web server to supply the trusted REMOTE_ADDR.
    return request.META.get("REMOTE_ADDR") or "unknown"


def _login_email(request):
    try:
        if int(request.META.get("CONTENT_LENGTH") or 0) > 4096:
            return ""
        if len(request.body) > 4096:
            return ""
        value = json.loads(request.body).get("email", "")
    except (ValueError, TypeError, AttributeError, UnicodeDecodeError, RequestDataTooBig, RawPostDataException):
        return ""
    return value.strip().casefold() if isinstance(value, str) and len(value) <= 254 else ""


def _counter_key(rule, identity):
    return f"cbr:auth-throttle:v1:{rule}:{_digest(identity)}"


def _increment(key, window):
    """Atomic increment for Django's shared cache implementations.

    add(..., 0) fixes the initial expiry window; incr is atomic with Redis,
    Memcached, and locmem, but a cross-worker shared cache is required.
    """
    cache.add(key, 0, timeout=window)
    try:
        return cache.incr(key)
    except ValueError:
        # Very rare expiry between add and incr. Retain a bounded window.
        cache.add(key, 1, timeout=window)
        return cache.get(key, 1)


def _windows(request, kind):
    ip = _client_ip(request)
    if kind == "login":
        rules = [("login_ip", ip)]
        email = _login_email(request)
        if email:
            rules.extend([
                ("login_ip_email", f"{ip}\x00{email}"),
                ("login_email", email),
            ])
        return rules
    if kind == "google":
        return [("google_ip", ip)]
    if kind == "link":
        return [("link_ip", ip)]
    if kind == "reset":
        return [("reset_ip", ip)]
    if kind == "forgot":
        return [("forgot_ip", ip)]
    return []


def _blocked(windows):
    for rule, identity in windows:
        limit, window = LIMITS[rule]
        key = _counter_key(rule, identity)
        if (cache.get(key, 0) or 0) >= limit:
            return window
    return None


def _too_many(retry_after):
    response = JsonResponse(
        {"detail": "Too many requests. Please wait and try again."},
        status=429,
    )
    # Conservative bound (the remaining window may be shorter).
    response["Retry-After"] = str(retry_after)
    response["Cache-Control"] = "no-store"
    return response


class AuthenticationThrottleMiddleware:
    """Rate limits login and reset without revealing whether emails exist."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method != "POST" or not getattr(settings, "CBR_AUTH_THROTTLE_ENABLED", True):
            return self.get_response(request)

        kind = PATHS.get(request.path_info)
        if kind is None:
            return self.get_response(request)

        windows = _windows(request, kind)
        try:
            retry_after = _blocked(windows)
            if retry_after is not None:
                return _too_many(retry_after)

            # The forgot endpoint returns the same answer whether or not an
            # account exists. Charge the IP budget before sending email.
            if kind == "forgot":
                for rule, identity in windows:
                    _increment(_counter_key(rule, identity), LIMITS[rule][1])
        except Exception:
            return self._cache_unavailable()

        # Do NOT swallow genuine exceptions from application views.
        response = self.get_response(request)
        if kind in FAILURE_STATUSES and response.status_code in FAILURE_STATUSES[kind]:
            try:
                for rule, identity in windows:
                    _increment(_counter_key(rule, identity), LIMITS[rule][1])
            except Exception:
                return self._cache_unavailable()
        return response

    @staticmethod
    def _cache_unavailable():
        # Production auth must fail closed if the rate-limit backend is down.
        logger.exception("Authentication throttle cache unavailable")
        response = JsonResponse(
            {"detail": "Authentication temporarily unavailable. Please retry later."},
            status=503,
        )
        response["Retry-After"] = "60"
        response["Cache-Control"] = "no-store"
        return response
