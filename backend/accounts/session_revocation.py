"""Module 0.7B3A: server-side invalidation of other Django login sessions.

A session carries the user's revocation generation. Rotating the generation
invalidates *all other* login sessions on their next HTTP request, regardless
of the underlying Django session store. Unlike scanning django_session,
this works with both database and cached_db session backends.

Install AFTER AuthenticationMiddleware and SessionLifetimeMiddleware.
"""

from django.contrib.auth import get_user_model, logout
from django.contrib.auth.models import AnonymousUser
from django.utils.deprecation import MiddlewareMixin

SESSION_GENERATION_KEY = "_cbr_auth_session_generation"


class SessionRevocationMiddleware(MiddlewareMixin):
    """Reject any cookie issued before the most recent revoke-other-sessions action."""

    def process_request(self, request):
        if not hasattr(request, "session") or not request.user.is_authenticated:
            return None

        generation = request.user.session_generation
        stamped = request.session.get(SESSION_GENERATION_KEY)

        if stamped is None and generation == 0:
            # Upgrade older sessions safely until the FIRST revocation.
            request.session[SESSION_GENERATION_KEY] = 0
            return None

        # A missing marker must NEVER adopt a nonzero generation; this would
        # let pre-migration sessions survive the first revocation.
        if type(stamped) is not int or stamped != generation:
            logout(request)
            request.user = AnonymousUser()
            request.cbr_session_revoked = True
        return None

    def process_response(self, request, response):
        session = getattr(request, "session", None)
        if session is None:
            return response

        # A login() inside the view happens after process_request. It flushes
        # the prior user's session when identities differ, so this is a fresh
        # authenticated session which needs the latest generation stamp.
        user_id = session.get("_auth_user_id")
        if user_id and SESSION_GENERATION_KEY not in session:
            generation = (
                get_user_model().objects
                .filter(pk=user_id, is_active=True)
                .values_list("session_generation", flat=True)
                .first()
            )
            if generation is not None:
                session[SESSION_GENERATION_KEY] = generation
        return response
