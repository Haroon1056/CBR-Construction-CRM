
from django.urls import path

from . import views
from . import settings_views
from . import avatar_views
from . import settings_views
from . import email_views
from . import password_views
from . import team_views
from . import workspace_views
from . import team_access_views
from . import audit_views
from . import session_revocation_views


urlpatterns = [
    path("csrf/", views.csrf_cookie, name="auth-csrf"),
    path("register/", views.register, name="auth-register"),
    path("login/", views.email_login, name="auth-login"),
    path("google/", views.google_login, name="auth-google"),
    path("google/link/", views.link_google, name="auth-google-link"),
    path("me/", views.current_user, name="auth-me"),
    path("logout/", views.email_logout, name="auth-logout"),
    path("avatar/", avatar_views.avatar, name="auth-avatar"),

    path(
        "profile/",
        settings_views.profile_settings,
        name="account-profile",
    ),
    path(
        "company/",
        settings_views.company_settings,
        name="account-company",
    ),

    path("email/resend/", email_views.resend_verification, name="auth-email-resend"),
    path("email/verify/", email_views.confirm_verification, name="auth-email-verify"),

    path("password/forgot/", password_views.forgot_password, name="auth-password-forgot"),
    path("password/reset/", password_views.reset_password, name="auth-password-reset"),
    path("password/change/", password_views.change_password, name="auth-password-change"),

    path("team/members/", team_views.team_members, name="team-members"),
    path("team/invitations/", team_views.invitations, name="team-invitations"),
    path("team/invitations/preview/", team_views.preview_invitation, name="team-invite-preview"),
    path("team/invitations/accept/", team_views.accept_invitation, name="team-invite-accept"),
    path("team/invitations/<uuid:invitation_id>/revoke/", team_views.revoke_invitation, name="team-invite-revoke"),
    path("team/workspaces/", workspace_views.my_workspaces, name="team-workspaces"),

    path("team/members/<uuid:member_id>/role/", team_access_views.update_member_role, name="team-member-role"),
    path("team/members/<uuid:member_id>/deactivate/", team_access_views.deactivate_member, name="team-member-deactivate"),
    path("team/members/<uuid:member_id>/reactivate/", team_access_views.reactivate_member, name="team-member-reactivate"),

    path("team/audit/", audit_views.company_security_events, name="team-security-audit"),

    path(
        "sessions/revoke-others/",
        session_revocation_views.revoke_other_sessions,
        name="session-revoke-others",
    ),
]
