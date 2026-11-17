
from django.http import JsonResponse
from django.views.decorators.http import require_GET


@require_GET
def health_check(request):
    return JsonResponse({
        "application": "CBR Construction",
        "module": "Foundation",
        "status": "ok",
        "version": "0.1.0",
    })
