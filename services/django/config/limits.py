from django.conf import settings
from django.http import JsonResponse


def body_limit(get_response):
    def check(request):
        length = request.META.get("CONTENT_LENGTH") or "0"
        if (
            not length.isdigit()
            or len(length) > 10
            or int(length) > settings.DATA_UPLOAD_MAX_MEMORY_SIZE
        ):
            return JsonResponse({"detail": "Request too large."}, status=413)
        return get_response(request)

    return check
