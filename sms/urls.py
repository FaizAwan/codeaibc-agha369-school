

# Serve the static front end (index.html + css/js) at the site root.
# Without this the published URL returned 404, because urlpatterns only
# contained admin/ and api/ routes.
from pathlib import Path as _Path

from django.conf import settings as _settings
from django.http import FileResponse as _FileResponse, Http404 as _Http404
from django.urls import re_path as _re_path


def _serve_frontend(request, path="index.html"):
    root = _Path(_settings.BASE_DIR).resolve()
    target = (root / path).resolve()
    if (
        root not in target.parents
        or target.suffix not in {".html", ".css", ".js"}
        or not target.is_file()
    ):
        raise _Http404
    return _FileResponse(open(target, "rb"))


_frontend_urlpatterns = [
    _re_path(r"^$", _serve_frontend),
    _re_path(
        r"^(?P<path>(?:index\.html|css/[\w.-]+|js/[\w.-]+))$",
        _serve_frontend,
    ),
]
from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from school import api, views

router = DefaultRouter()
for prefix, viewset in api.REGISTRY.items():
    router.register(prefix, viewset, basename=prefix)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include(router.urls)),
    path("api/auth/login/", views.LoginView.as_view(), name="login"),
    path("api/auth/me/", views.MeView.as_view(), name="me"),
    path("api/reports/attendance/", views.AttendanceReportView.as_view()),
    path("api/reports/fees/", views.FeeReportView.as_view()),
    path("api/students/<int:pk>/result-card/", views.ResultCardView.as_view()),
]
urlpatterns += _frontend_urlpatterns