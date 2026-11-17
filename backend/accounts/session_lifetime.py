"""Module 0.7B2: inactivity and absolute lifetime for Django login sessions.

This middleware does not replace Django's authentication, CSRF, or session backend.
Install AFTER AuthenticationMiddleware (and the existing auth throttle) and
BEFORE MessageMiddleware. No new database tables or auth API changes required.
"""

from datetime import timedelta

from django.conf import settings
from django.contrib.auth import logout
from django.contrib.auth.models import AnonymousUser
from django.utils import timezone
from django.utils.deprecation import MiddlewareMixin

SESSION_STARTED = "_cbr_auth_session_started"
SESSION_LAST_ACTIVITY = "_cbr_auth_session_last_activity"

# Passive background calls do not keep a session alive on their own.
PASSIVE_PATHS = frozenset({
    "/api/auth/me/",
    "/api/auth/csrf/",
    "/api/auth/avatar/",
    "/api/auth/team/workspaces/",
})


def _policy():
    idle = int(getattr(settings, "CBR_SESSION_IDLE_SECONDS", 30 * 60))
    absolute = int(getattr(settings, "CBR_SESSION_MAX_SECONDS", 12 * 60 * 60))
    touch = int(getattr(settings, "CBR_SESSION_TOUCH_SECONDS", 60))
    if not (0 < touch < idle <= absolute):
        raise ValueError(
            "Session policy requires 0 < touch < idle <= absolute."
        )
    return idle, absolute, touch


def _is_activity(request):
    return request.path not in PASSIVE_PATHS


def _stamp_first_login(request, now, absolute):
    """Stamp once; pin DB/cookie expiry to the absolute start time."""
    request.session[SESSION_STARTED] = now.timestamp()
    request.session[SESSION_LAST_ACTIVITY] = now.timestamp()
    request.session.set_expiry(now + timedelta(seconds=absolute))


class SessionLifetimeMiddleware(MiddlewareMixin):
    """Reject expired sessions before views and stamp successful new logins."""

    def process_request(self, request):
        if not hasattr(request, "session"):
            return None
        if not request.user.is_authenticated:
            return None

        idle, absolute, touch = _policy()
        now = timezone.now()
        current = now.timestamp()
        started = request.session.get(SESSION_STARTED)
        last_activity = request.session.get(SESSION_LAST_ACTIVITY)

        # Sessions created before this feature is enabled start their timeout
        # when they are first observed. No silent logging out of existing users.
        if started is None and last_activity is None:
            _stamp_first_login(request, now, absolute)
            return None

        invalid_timestamps = (
            not isinstance(started, (int, float))
            or isinstance(started, bool)
            or not isinstance(last_activity, (int, float))
            or isinstance(last_activity, bool)
            or last_activity < started
            or started > current + 60
            or last_activity > current + 60
        )
        if invalid_timestamps or current - started >= absolute or current - last_activity >= idle:
            logout(request)  # Flush server-side session and rotate the cookie.
            request.user = AnonymousUser()  # The current request must also be anonymous.
            request.cbr_session_expired = True
            return None

        if _is_activity(request) and current - last_activity >= touch:
            # Don't call set_expiry here: the absolute limit must never slide.
            request.session[SESSION_LAST_ACTIVITY] = current
        return None

    def process_response(self, request, response):
        session = getattr(request, "session", None)
        if session is None:
            return response

        # The login() call inside a view happens *after* process_request.
        # Detect its result before SessionMiddleware serializes the session.
        if session.get("_auth_user_id") and SESSION_STARTED not in session:
            _, absolute, _ = _policy()
            _stamp_first_login(request, timezone.now(), absolute)

        return response
