from django.urls import path
from .views import AnalyticsReportView, DashboardSummaryView, ReportExportView

urlpatterns = [
    path("dashboard/", DashboardSummaryView.as_view(), name="dashboard-summary"),
    path("analytics/", AnalyticsReportView.as_view(), name="analytics-report"),
    path("export/<str:report_type>/", ReportExportView.as_view(), name="report-export"),
]
