from decimal import Decimal
from django.http import HttpResponse
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from apps.accounts.permissions import (
    ROLE_HR_ADMIN,
    ROLE_PAYROLL_ADMIN,
    ROLE_SUPER_ADMIN,
    IsPayrollAdmin,
    get_employee_for_user,
)
from apps.audit.services import log_audit_event
from .models import (
    EmployeeSalary,
    PayrollRun,
    Payslip,
    SalaryAdjustment,
    SalaryStructure,
    StatutoryRuleConfig,
)
from .pdf import render_payslip_pdf
from .serializers import (
    EmployeeSalarySerializer,
    PayrollRunSerializer,
    PayslipSerializer,
    SalaryAdjustmentSerializer,
    SalaryStructureSerializer,
    StatutoryRuleConfigSerializer,
)
from .services import (
    approve_payroll_run,
    lock_payroll_run,
    process_payroll_run,
    reopen_payroll_run,
)


class StatutoryRuleConfigViewSet(viewsets.ModelViewSet):
    queryset = StatutoryRuleConfig.objects.all()
    serializer_class = StatutoryRuleConfigSerializer
    permission_classes = [IsPayrollAdmin]
    filterset_fields = ["rule_type", "is_active"]
    search_fields = ["name", "description"]


class SalaryStructureViewSet(viewsets.ModelViewSet):
    queryset = SalaryStructure.objects.prefetch_related("components").all()
    serializer_class = SalaryStructureSerializer
    permission_classes = [IsPayrollAdmin]
    filterset_fields = ["is_active"]
    search_fields = ["name", "code"]


class EmployeeSalaryViewSet(viewsets.ModelViewSet):
    serializer_class = EmployeeSalarySerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["employee", "is_active", "structure"]
    search_fields = ["employee__first_name", "employee__last_name", "employee__employee_id"]

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [IsPayrollAdmin()]
        return [IsAuthenticated()]

    def get_queryset(self):
        user = self.request.user
        qs = EmployeeSalary.objects.select_related("employee", "structure")
        if user.has_role(ROLE_SUPER_ADMIN, ROLE_PAYROLL_ADMIN):
            return qs
        if user.has_role(ROLE_HR_ADMIN):
            return qs
        emp = get_employee_for_user(user)
        if not emp:
            return qs.none()
        return qs.filter(employee=emp)

    def create(self, request, *args, **kwargs):
        if not request.user.has_role(ROLE_SUPER_ADMIN, ROLE_PAYROLL_ADMIN):
            self.permission_denied(request, message="Only Payroll Admin or Super Admin can assign salaries.")
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        annual_ctc = serializer.validated_data["annual_ctc"]
        monthly_gross = serializer.validated_data.get("monthly_gross") or (annual_ctc / Decimal("12")).quantize(
            Decimal("0.01")
        )
        # Deactivate prior active salary revision if creating a new active one
        if serializer.validated_data.get("is_active", True):
            EmployeeSalary.objects.filter(
                employee=serializer.validated_data["employee"], is_active=True
            ).update(is_active=False)
        obj = serializer.save(monthly_gross=monthly_gross, approved_by=request.user)
        log_audit_event(
            actor=request.user,
            module="payroll",
            action="CREATE",
            entity_type="EmployeeSalary",
            entity_id=obj.id,
            description=f"Assigned salary revision CTC {obj.annual_ctc} to {obj.employee.employee_id}",
            request=request,
        )
        return Response(EmployeeSalarySerializer(obj).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        if not request.user.has_role(ROLE_SUPER_ADMIN, ROLE_PAYROLL_ADMIN):
            self.permission_denied(request, message="Only Payroll Admin or Super Admin can modify salaries.")
        return super().update(request, *args, **kwargs)


class SalaryAdjustmentViewSet(viewsets.ModelViewSet):
    queryset = SalaryAdjustment.objects.select_related("employee").all()
    serializer_class = SalaryAdjustmentSerializer
    permission_classes = [IsPayrollAdmin]
    filterset_fields = ["employee", "adjustment_type", "status", "payroll_month", "payroll_year"]

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        adj = self.get_object()
        if adj.status != "PENDING":
            raise ValidationError(f"Only pending adjustments can be approved (current status: {adj.status}).")
        adj.status = "APPROVED"
        adj.approved_by = request.user
        adj.save(update_fields=["status", "approved_by"])
        log_audit_event(
            actor=request.user,
            module="payroll",
            action="APPROVE",
            entity_type="SalaryAdjustment",
            entity_id=adj.id,
            description=f"Approved {adj.adjustment_type} adjustment ({adj.amount}) for {adj.employee.employee_id}",
            request=request,
        )
        return Response(SalaryAdjustmentSerializer(adj).data)


class PayrollRunViewSet(viewsets.ModelViewSet):
    queryset = PayrollRun.objects.prefetch_related("items__employee", "items__employee__department").all()
    serializer_class = PayrollRunSerializer
    permission_classes = [IsPayrollAdmin]
    filterset_fields = ["month", "year", "status"]

    def _ensure_mutable(self, run: PayrollRun):
        if run.status in ("APPROVED", "LOCKED"):
            raise ValidationError(
                f"Cannot modify or delete a payroll run with status '{run.status}'. Reopen it first with a reason."
            )

    def update(self, request, *args, **kwargs):
        self._ensure_mutable(self.get_object())
        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        self._ensure_mutable(self.get_object())
        return super().destroy(request, *args, **kwargs)

    @action(detail=True, methods=["post"])
    def process(self, request, pk=None):
        run = self.get_object()
        updated = process_payroll_run(run, actor=request.user, request=request)
        return Response(PayrollRunSerializer(updated).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        run = self.get_object()
        updated = approve_payroll_run(run, actor=request.user, request=request)
        return Response(PayrollRunSerializer(updated).data)

    @action(detail=True, methods=["post"])
    def lock(self, request, pk=None):
        run = self.get_object()
        updated = lock_payroll_run(run, actor=request.user, request=request)
        return Response(PayrollRunSerializer(updated).data)

    @action(detail=True, methods=["post"])
    def reopen(self, request, pk=None):
        run = self.get_object()
        updated = reopen_payroll_run(
            run, actor=request.user, reason=request.data.get("reason", ""), request=request
        )
        return Response(PayrollRunSerializer(updated).data)


class PayslipViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = PayslipSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["employee", "month", "year", "is_published"]

    def get_queryset(self):
        user = self.request.user
        qs = Payslip.objects.select_related(
            "employee", "employee__department", "employee__designation", "payroll_item"
        )
        if user.has_role(ROLE_SUPER_ADMIN, ROLE_PAYROLL_ADMIN):
            return qs
        emp = get_employee_for_user(user)
        if not emp:
            return qs.none()
        return qs.filter(employee=emp, is_published=True)

    @action(detail=True, methods=["get"])
    def pdf(self, request, pk=None):
        payslip = self.get_object()
        pdf_bytes = render_payslip_pdf(payslip)
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{payslip.payslip_number}.pdf"'
        return response
