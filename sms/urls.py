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