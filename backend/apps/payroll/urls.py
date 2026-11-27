from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import (
    EmployeeSalaryViewSet,
    PayrollRunViewSet,
    PayslipViewSet,
    SalaryAdjustmentViewSet,
    SalaryStructureViewSet,
    StatutoryRuleConfigViewSet,
)

router = DefaultRouter()
router.register("statutory-rules", StatutoryRuleConfigViewSet, basename="statutory-rule")
router.register("structures", SalaryStructureViewSet, basename="salary-structure")
router.register("employee-salaries", EmployeeSalaryViewSet, basename="employee-salary")
router.register("adjustments", SalaryAdjustmentViewSet, basename="salary-adjustment")
router.register("runs", PayrollRunViewSet, basename="payroll-run")
router.register("payslips", PayslipViewSet, basename="payslip")

urlpatterns = [
    path("", include(router.urls)),
]
