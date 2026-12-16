from django.contrib import admin
from django.conf import settings
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView, SpectacularRedocView
from django.urls import include, path
from django.http import JsonResponse
from config import browser_auth
from config.web import web_asset, web_index, web_config, platform_index, platform_asset

def health(request):
    return JsonResponse({"status": "ok"})

urlpatterns = [
    path("", web_index),
    path("platform/assets/<path:name>", platform_asset),
    path("platform/", platform_index),
    path("platform/<path:route>", platform_index),
    path("browser-auth/csrf/", browser_auth.csrf),
    path("browser-auth/login/", browser_auth.login),
    path("browser-auth/refresh/", browser_auth.refresh),
    path("browser-auth/logout/", browser_auth.logout),
    path("app/<path:name>", web_asset),
    path("sw.js", web_asset, {"name": "sw.js"}),
    path("web-config/", web_config),
    path("admin/", admin.site.urls),
    path("api/v1/accounts/", include("apps.accounts.urls")),
    path("api/v1/foodtrucks/", include("apps.foodtrucks.urls")),
    path("api/v1/menu/", include("apps.menu.urls")),
    path("api/v1/cart/", include("apps.cart.urls")),
    path("api/v1/subscriptions/", include("apps.subscriptions.urls")),
    path("api/v1/orders/", include("apps.orders.urls")),
    path("api/v1/payments/", include("apps.payments.urls")),
    path("api/v1/realtime/", include("apps.realtime.urls")),
    path("api/v1/health/", health, name="health"),
]

if settings.API_DOCS_ENABLED:
    urlpatterns += [
        path("api/schema/", SpectacularAPIView.as_view(), name="api-schema"),
        path("api/docs/", SpectacularSwaggerView.as_view(url_name="api-schema"), name="api-docs"),
        path("api/redoc/", SpectacularRedocView.as_view(url_name="api-schema"), name="api-redoc"),
    ]
