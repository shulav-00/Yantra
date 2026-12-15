from pathlib import Path
from django.conf import settings
from django.http import FileResponse, Http404, JsonResponse
from django.views.decorators.http import require_safe

ROOT = settings.BASE_DIR.parent / "frontend"
ASSETS = {"app.js": "text/javascript", "style.css": "text/css",
          "manifest.webmanifest": "application/manifest+json", "sw.js": "text/javascript",
          "logo.webp": "image/webp", "icon.svg": "image/svg+xml"}

@require_safe
def web_index(request):
    response = FileResponse((ROOT / "index.html").open("rb"), content_type="text/html")
    response["Cache-Control"] = "no-store"
    return response

@require_safe
def web_asset(request, name):
    if name not in ASSETS or not (ROOT / name).is_file():
        raise Http404
    response = FileResponse((ROOT / name).open("rb"), content_type=ASSETS[name])
    response["Cache-Control"] = "no-cache"
    return response

@require_safe
def web_config(request):
    key = settings.STRIPE_PUBLISHABLE_KEY
    return JsonResponse({"stripe_publishable_key": key if key.startswith("pk_test_") else ""})
