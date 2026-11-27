from django.db.models import Q
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from apps.accounts.permissions import (
    ROLE_HR_ADMIN,
    ROLE_MANAGER,
    ROLE_PAYROLL_ADMIN,
    ROLE_SUPER_ADMIN,
    get_employee_for_user,
    is_manager_of_employee,
)
from .models import Timesheet
from .serializers import TimesheetSerializer


class TimesheetViewSet(viewsets.ModelViewSet):
    serializer_class = TimesheetSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["employee", "project", "status", "is_billable", "date"]

    def get_queryset(self):
        user = self.request.user
        qs = Timesheet.objects.select_related("employee", "project")
        if user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_PAYROLL_ADMIN):
            return qs
        emp = get_employee_for_user(user)
        if not emp:
            return qs.none()
        if user.has_role(ROLE_MANAGER):
            return qs.filter(Q(employee=emp) | Q(employee__reporting_manager=emp) | Q(project__manager=emp)).distinct()
        return qs.filter(employee=emp)

    def perform_create(self, serializer):
        emp = get_employee_for_user(self.request.user)
        if not emp:
            raise ValidationError("No employee profile linked to your account.")
        serializer.save(employee=emp, status="DRAFT")

    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        ts = self.get_object()
        if ts.status not in ("DRAFT", "REJECTED"):
            raise ValidationError("Only draft or rejected timesheets can be submitted.")
        ts.status = "SUBMITTED"
        ts.save(update_fields=["status"])
        return Response(TimesheetSerializer(ts).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        ts = self.get_object()
        if not (
            request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN)
            or is_manager_of_employee(request.user, ts.employee)
        ):
            self.permission_denied(request)
        ts.status = "APPROVED"
        ts.approved_by = request.user
        ts.approved_at = timezone.now()
        ts.review_notes = request.data.get("review_notes", "")
        ts.save()
        return Response(TimesheetSerializer(ts).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        ts = self.get_object()
        if not (
            request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN)
            or is_manager_of_employee(request.user, ts.employee)
        ):
            self.permission_denied(request)
        ts.status = "REJECTED"
        ts.approved_by = request.user
        ts.approved_at = timezone.now()
        ts.review_notes = request.data.get("review_notes", "")
        ts.save()
        return Response(TimesheetSerializer(ts).data)
