"""Canonical authenticated profile photo URL shared by auth/session/profile serializers."""

def avatar_url(user):
    if not user.avatar:
        return None
    timestamp = int(user.avatar_updated_at.timestamp()) if user.avatar_updated_at else 0
    return f"/api/auth/avatar/?v={timestamp}"
