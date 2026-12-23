from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView


def health_check(request):
    return JsonResponse({"status": "ok", "service": "hrms-backend"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health_check, name="health-check"),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/schema/swagger-ui/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/schema/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    path("api/v1/", include("apps.accounts.urls")),
    path("api/v1/organization/", include("apps.organization.urls")),
    path("api/v1/employees/", include("apps.employees.urls")),
    path("api/v1/attendance/", include("apps.attendance.urls")),
    path("api/v1/leave/", include("apps.leave_management.urls")),
    path("api/v1/payroll/", include("apps.payroll.urls")),
    path("api/v1/recruitment/", include("apps.recruitment.urls")),
    path("api/v1/onboarding/", include("apps.onboarding.urls")),
    path("api/v1/performance/", include("apps.performance.urls")),
    path("api/v1/assets/", include("apps.assets.urls")),
    path("api/v1/projects/", include("apps.projects.urls")),
    path("api/v1/timesheets/", include("apps.timesheets.urls")),
    path("api/v1/offboarding/", include("apps.offboarding.urls")),
    path("api/v1/notifications/", include("apps.notifications.urls")),
    path("api/v1/reports/", include("apps.reports.urls")),
    path("api/v1/audit-logs/", include("apps.audit.urls")),
    path("api/v1/ai/", include("apps.ai.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
