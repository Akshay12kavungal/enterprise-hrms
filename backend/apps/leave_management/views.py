import csv
from django.db.models import Q
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import mixins, status, views, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from config.security import sanitize_csv_cell
from apps.accounts.permissions import (
    ROLE_HR_ADMIN,
    ROLE_MANAGER,
    ROLE_PAYROLL_ADMIN,
    ROLE_SUPER_ADMIN,
    ReadOnlyOrHRAdmin,
    get_employee_for_user,
    is_manager_of_employee,
)
from .models import LeaveBalance, LeavePolicy, LeaveRequest, LeaveType
from .serializers import (
    LeaveBalanceSerializer,
    LeavePolicySerializer,
    LeaveRequestSerializer,
    LeaveTypeSerializer,
)
from .services import (
    apply_for_leave,
    approve_leave_request,
    cancel_leave_request,
    hr_override_leave_request,
    reject_leave_request,
    run_leave_accrual,
)


class LeaveTypeViewSet(viewsets.ModelViewSet):
    queryset = LeaveType.objects.all()
    serializer_class = LeaveTypeSerializer
    permission_classes = [ReadOnlyOrHRAdmin]
    filterset_fields = ["is_active", "is_paid"]
    search_fields = ["name", "code"]


class LeavePolicyViewSet(viewsets.ModelViewSet):
    queryset = LeavePolicy.objects.select_related("leave_type").all()
    serializer_class = LeavePolicySerializer
    permission_classes = [ReadOnlyOrHRAdmin]
    filterset_fields = ["is_active", "leave_type", "accrual_frequency"]


class LeaveBalanceViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = LeaveBalanceSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["employee", "leave_type", "year"]

    def get_queryset(self):
        user = self.request.user
        qs = LeaveBalance.objects.select_related("employee", "leave_type")
        if user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_PAYROLL_ADMIN):
            return qs
        emp = get_employee_for_user(user)
        if not emp:
            return qs.none()
        if user.has_role(ROLE_MANAGER):
            return qs.filter(Q(employee=emp) | Q(employee__reporting_manager=emp))
        return qs.filter(employee=emp)

    @action(detail=False, methods=["post"])
    def accrue(self, request):
        if not request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
            self.permission_denied(request, message="Only HR Admin can trigger leave accrual.")
        year = request.data.get("year")
        count = run_leave_accrual(year=int(year) if year else None)
        return Response({"detail": f"Accrued leave balances for {count} employee-policy pairs."})


class LeaveRequestViewSet(
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = LeaveRequestSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["status", "leave_type", "employee"]
    search_fields = ["employee__first_name", "employee__last_name", "employee__employee_id", "reason"]

    def get_queryset(self):
        user = self.request.user
        qs = LeaveRequest.objects.select_related(
            "employee", "employee__department", "leave_type", "reviewed_by"
        ).prefetch_related("audit_trail__actor")
        if user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_PAYROLL_ADMIN):
            return qs
        emp = get_employee_for_user(user)
        if not emp:
            return qs.none()
        if user.has_role(ROLE_MANAGER):
            return qs.filter(Q(employee=emp) | Q(employee__reporting_manager=emp))
        return qs.filter(employee=emp)

    def create(self, request, *args, **kwargs):
        emp = get_employee_for_user(request.user)
        if not emp:
            raise ValidationError("No employee profile linked to your account.")
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        leave_req = apply_for_leave(
            employee=emp,
            leave_type=data["leave_type"],
            start_date=data["start_date"],
            end_date=data["end_date"],
            is_half_day=data.get("is_half_day", False),
            half_day_session=data.get("half_day_session", ""),
            reason=data["reason"],
            actor=request.user,
            request=request,
        )
        return Response(LeaveRequestSerializer(leave_req).data, status=status.HTTP_201_CREATED)

    def _can_review(self, user, leave_req: LeaveRequest) -> bool:
        if user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
            return True
        return is_manager_of_employee(user, leave_req.employee)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        leave_req = self.get_object()
        if not self._can_review(request.user, leave_req):
            self.permission_denied(request, message="You cannot approve this leave request.")
        updated = approve_leave_request(
            leave_req,
            reviewer=request.user,
            review_notes=request.data.get("review_notes", ""),
            request=request,
        )
        return Response(LeaveRequestSerializer(updated).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        leave_req = self.get_object()
        if not self._can_review(request.user, leave_req):
            self.permission_denied(request, message="You cannot reject this leave request.")
        updated = reject_leave_request(
            leave_req,
            reviewer=request.user,
            review_notes=request.data.get("review_notes", ""),
            request=request,
        )
        return Response(LeaveRequestSerializer(updated).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        leave_req = self.get_object()
        emp = get_employee_for_user(request.user)
        if not (
            request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN)
            or (emp and emp.id == leave_req.employee_id)
        ):
            self.permission_denied(request, message="You cannot cancel another employee's leave.")
        updated = cancel_leave_request(
            leave_req,
            actor=request.user,
            reason=request.data.get("reason", ""),
            request=request,
        )
        return Response(LeaveRequestSerializer(updated).data)

    @action(detail=True, methods=["post"], url_path="hr-override")
    def hr_override(self, request, pk=None):
        if not request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
            self.permission_denied(request, message="Only HR Admin or Super Admin can override leave status.")
        leave_req = self.get_object()
        updated = hr_override_leave_request(
            leave_req,
            hr_user=request.user,
            new_status=request.data.get("status", ""),
            override_reason=request.data.get("override_reason", ""),
            request=request,
        )
        return Response(LeaveRequestSerializer(updated).data)


class LeaveReportExportView(views.APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "sensitive_export"

    def get(self, request):
        user = request.user
        if not user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_PAYROLL_ADMIN, ROLE_MANAGER):
            self.permission_denied(request)
        qs = LeaveRequest.objects.select_related("employee", "leave_type").order_by("-start_date")
        if not user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_PAYROLL_ADMIN):
            emp = get_employee_for_user(user)
            if not emp:
                qs = qs.none()
            else:
                qs = qs.filter(Q(employee=emp) | Q(employee__reporting_manager=emp))
        year = request.query_params.get("year") or timezone.localdate().year
        qs = qs.filter(start_date__year=year)

        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = f'attachment; filename="leave_report_{year}.csv"'
        writer = csv.writer(response)
        writer.writerow(["Employee ID", "Name", "Leave Type", "Start Date", "End Date", "Days", "Status", "HR Override"])
        for req in qs:
            writer.writerow([
                sanitize_csv_cell(req.employee.employee_id),
                sanitize_csv_cell(req.employee.full_name),
                sanitize_csv_cell(req.leave_type.code),
                req.start_date.isoformat(),
                req.end_date.isoformat(),
                str(req.total_days),
                sanitize_csv_cell(req.status),
                "Yes" if req.is_hr_override else "No",
            ])
        return response
