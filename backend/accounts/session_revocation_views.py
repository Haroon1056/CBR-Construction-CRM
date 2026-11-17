"""Revoke other signed-in sessions without disrupting this browser's session."""

from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST

from .models import User
from .session_lifetime import SESSION_STARTED
from .session_revocation import SESSION_GENERATION_KEY
from .views import error

# Unlike routine account mutations, revoking access to all other devices
# requires the user to have signed in recently. Covers Google-only accounts.
REAUTH_WINDOW_SECONDS = 5 * 60


@require_POST
@csrf_protect
def revoke_other_sessions(request):
    if not request.user.is_authenticated:
        return error("Authentication required.", 401)

    started = request.session.get(SESSION_STARTED)
    elapsed = timezone.now().timestamp() - started if type(started) in (int, float) else None
    if elapsed is None or not 0 <= elapsed <= REAUTH_WINDOW_SECONDS:
        return error(
            "Please sign out and sign in again before revoking other sessions.",
            403,
        )

    with transaction.atomic():
        # Serialize concurrent requests so neither loses an increment.
        user = User.objects.select_for_update().get(pk=request.user.pk)
        user.session_generation += 1
        user.save(update_fields=["session_generation"])
        request.session[SESSION_GENERATION_KEY] = user.session_generation

    response = JsonResponse({"detail": "Other sessions revoked. Current session preserved."})
    response["Cache-Control"] = "no-store"
    return response
