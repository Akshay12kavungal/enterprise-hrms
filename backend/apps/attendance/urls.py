from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import (
    AttendanceCalendarView,
    AttendanceCorrectionViewSet,
    AttendanceExportView,
    AttendanceRecordViewSet,
    CheckInView,
    CheckOutView,
    TodayAttendanceStatusView,
    WFHRequestViewSet,
)

router = DefaultRouter()
router.register("records", AttendanceRecordViewSet, basename="attendance-record")
router.register("corrections", AttendanceCorrectionViewSet, basename="attendance-correction")
router.register("wfh-requests", WFHRequestViewSet, basename="wfh-request")

urlpatterns = [
    path("check-in/", CheckInView.as_view(), name="attendance-check-in"),
    path("check-out/", CheckOutView.as_view(), name="attendance-check-out"),
    path("today/", TodayAttendanceStatusView.as_view(), name="attendance-today"),
    path("calendar/", AttendanceCalendarView.as_view(), name="attendance-calendar"),
    path("export/", AttendanceExportView.as_view(), name="attendance-export"),
    path("", include(router.urls)),
]
