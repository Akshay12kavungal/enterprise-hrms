from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import (
    AnnouncementViewSet,
    CompanySettingsView,
    DepartmentViewSet,
    DesignationViewSet,
    HolidayViewSet,
    OrgChartView,
    ShiftViewSet,
    WorkLocationViewSet,
)

router = DefaultRouter()
router.register("departments", DepartmentViewSet, basename="department")
router.register("designations", DesignationViewSet, basename="designation")
router.register("locations", WorkLocationViewSet, basename="work-location")
router.register("shifts", ShiftViewSet, basename="shift")
router.register("holidays", HolidayViewSet, basename="holiday")
router.register("announcements", AnnouncementViewSet, basename="announcement")

urlpatterns = [
    path("settings/", CompanySettingsView.as_view(), name="company-settings"),
    path("org-chart/", OrgChartView.as_view(), name="org-chart"),
    path("", include(router.urls)),
]
