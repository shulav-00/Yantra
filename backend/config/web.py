from pathlib import Path
import json
from django.conf import settings
from django.http import FileResponse, Http404, JsonResponse
from django.views.decorators.http import require_safe

ROOT = settings.BASE_DIR.parent / "frontend"
ASSETS = {"app.js": "text/javascript", "style.css": "text/css",
          "manifest.webmanifest": "application/manifest+json", "sw.js": "text/javascript",
          "logo.webp": "image/webp", "icon.svg": "image/svg+xml",
          "icon-192.png": "image/png", "icon-512.png": "image/png"}

@require_safe
def web_index(request):
    response = FileResponse((ROOT / "index.html").open("rb"), content_type="text/html")
    response["Cache-Control"] = "no-store"
    return response

@require_safe
def web_asset(request, name):
    if name == "manifest.webmanifest":
        data = json.loads((ROOT / name).read_text())
        if all((ROOT / f"icon-{size}.png").is_file() for size in (192, 512)):
            data["icons"] = [{"src": f"/app/icon-{size}.png", "sizes": f"{size}x{size}", "type": "image/png", "purpose": "any"} for size in (192, 512)]
        response = JsonResponse(data, content_type="application/manifest+json")
        response["Cache-Control"] = "no-cache"
        return response
    if name not in ASSETS or not (ROOT / name).is_file():
        raise Http404
    response = FileResponse((ROOT / name).open("rb"), content_type=ASSETS[name])
    response["Cache-Control"] = "no-cache"
    return response

@require_safe
def web_config(request):
    key = settings.STRIPE_PUBLISHABLE_KEY
    return JsonResponse({"stripe_publishable_key": key if key.startswith("pk_test_") else ""})


@require_safe
def platform_index(request, route=""):
    """Serve the React entry point; the API independently enforces admin permissions."""
    entry = ROOT / "dist" / "react" / "index.html"
    if not entry.is_file():
        from django.http import HttpResponse
        return HttpResponse("React frontend not built. Run npm install and npm run build in frontend.", status=503, content_type="text/plain")
    response = FileResponse(entry.open("rb"), content_type="text/html")
    response["Cache-Control"] = "no-store"
    return response


@require_safe
def platform_asset(request, name):
    import mimetypes
    assets = (ROOT / "dist" / "assets").resolve()
    target = (assets / name).resolve()
    if not target.is_relative_to(assets) or not target.is_file() or target.suffix not in (".js", ".css", ".svg", ".png", ".webp", ".woff2"):
        raise Http404
    response = FileResponse(target.open("rb"), content_type=mimetypes.guess_type(target.name)[0] or "application/octet-stream")
    response["Cache-Control"] = "public, max-age=31536000, immutable"
    return response
