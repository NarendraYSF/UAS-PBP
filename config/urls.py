"""Root URL configuration for the Student Achievement and Portfolio System."""

import re

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

from core.views import health_check

urlpatterns = [
    path("health/", health_check, name="health_check"),
    path("admin/", admin.site.urls),
    path("", include("dashboard.urls")),
    path("accounts/", include("accounts.urls")),
    path("students/", include("students.urls")),
    path("achievements/", include("achievements.urls")),
    path("portfolio/", include("portfolio.urls")),
    path("core/", include("core.urls")),
]

# Media files are served by Django in DEBUG mode, or when SERVE_MEDIA=True
# (for PaaS deployments using a persistent volume without a separate Nginx proxy).
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
elif settings.SERVE_MEDIA:
    media_prefix = settings.MEDIA_URL.lstrip("/")
    urlpatterns += [
        re_path(
            rf"^{re.escape(media_prefix)}(?P<path>.*)$",
            serve,
            {"document_root": settings.MEDIA_ROOT},
        ),
    ]

handler404 = "core.views.handler404"
handler403 = "core.views.handler403"
