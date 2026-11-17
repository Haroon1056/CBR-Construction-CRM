"""Module 0 profile photos. User-owned files, authenticated delivery; no public media route."""
from io import BytesIO
from uuid import uuid4

from django.core.files.base import ContentFile
from django.http import FileResponse, JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from PIL import Image, ImageOps, UnidentifiedImageError

from .avatar_utils import avatar_url

MAX_BYTES = 2 * 1024 * 1024
MAX_PIXELS = 20_000_000


@require_http_methods(["GET", "POST", "DELETE"])
def avatar(request):
    if not request.user.is_authenticated or not request.user.is_active:
        return JsonResponse({"detail": "Authentication required."}, status=401)

    user = request.user

    if request.method == "GET":
        if not user.avatar:
            return JsonResponse({"detail": "No profile photo."}, status=404)
        try:
            file = user.avatar.open("rb")
        except (FileNotFoundError, OSError):
            return JsonResponse({"detail": "Profile photo unavailable."}, status=404)
        response = FileResponse(file, content_type="image/jpeg")
        response["Cache-Control"] = "private, max-age=60"
        response["X-Content-Type-Options"] = "nosniff"
        return response

    if request.method == "DELETE":
        if user.avatar:
            old_name = user.avatar.name
            storage = user.avatar.storage
            user.avatar = ""
            user.avatar_updated_at = timezone.now()
            user.save(update_fields=["avatar", "avatar_updated_at"])
            storage.delete(old_name)
        return JsonResponse({"avatar_url": None, "detail": "Profile photo removed."})

    uploaded = request.FILES.get("avatar")
    if uploaded is None:
        return JsonResponse({"detail": "Choose a profile photo."}, status=400)
    if uploaded.size > MAX_BYTES:
        return JsonResponse({"detail": "Photo must be 2 MB or smaller."}, status=400)

    try:
        uploaded.seek(0)
        with Image.open(uploaded) as check:
            if check.format not in ("JPEG", "PNG", "WEBP"):
                return JsonResponse({"detail": "Use JPEG, PNG or WebP."}, status=400)
            if check.width * check.height > MAX_PIXELS:
                return JsonResponse({"detail": "Image dimensions are too large."}, status=400)
            check.verify()
        uploaded.seek(0)
        with Image.open(uploaded) as original:
            image = ImageOps.exif_transpose(original)
            if image.width < 96 or image.height < 96:
                return JsonResponse({"detail": "Photo must be at least 96×96 pixels."}, status=400)
            image.thumbnail((512, 512), Image.Resampling.LANCZOS)
            if image.mode in ("RGBA", "LA"):
                canvas = Image.new("RGB", image.size, "white")
                canvas.paste(image, mask=image.getchannel("A"))
                image = canvas
            else:
                image = image.convert("RGB")
            buffer = BytesIO()
            image.save(buffer, format="JPEG", quality=86, optimize=True)
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        return JsonResponse({"detail": "The photo could not be read safely."}, status=400)

    old_name = user.avatar.name if user.avatar else None
    file_name = f"{uuid4().hex}.jpg"
    user.avatar.save(file_name, ContentFile(buffer.getvalue()), save=False)
    user.avatar_updated_at = timezone.now()
    user.save(update_fields=["avatar", "avatar_updated_at"])
    if old_name:
        user.avatar.storage.delete(old_name)
    return JsonResponse({"avatar_url": avatar_url(user), "detail": "Profile photo updated."})
