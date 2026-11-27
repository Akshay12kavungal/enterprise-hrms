from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import (
    LeaveBalanceViewSet,
    LeavePolicyViewSet,
    LeaveReportExportView,
    LeaveRequestViewSet,
    LeaveTypeViewSet,
)

router = DefaultRouter()
router.register("types", LeaveTypeViewSet, basename="leave-type")
router.register("policies", LeavePolicyViewSet, basename="leave-policy")
router.register("balances", LeaveBalanceViewSet, basename="leave-balance")
router.register("requests", LeaveRequestViewSet, basename="leave-request")

urlpatterns = [
    path("export/", LeaveReportExportView.as_view(), name="leave-export"),
    path("", include(router.urls)),
]
