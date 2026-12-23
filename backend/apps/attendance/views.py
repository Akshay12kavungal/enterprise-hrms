import csv
from django.db.models import Q
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status, views, viewsets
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
    get_employee_for_user,
    is_manager_of_employee,
)
from apps.employees.models import Employee
from apps.organization.models import Holiday
from .models import AttendanceCorrectionRequest, AttendanceRecord, WFHRequest
from .serializers import (
    AttendanceCorrectionSerializer,
    AttendanceRecordSerializer,
    CheckInSerializer,
    CheckOutSerializer,
    WFHRequestSerializer,
)
from .services import (
    approve_correction_request,
    calculate_attendance_metrics,
    perform_check_in,
    perform_check_out,
    reject_correction_request,
    review_wfh_request,
)


class AttendanceRecordViewSet(viewsets.ModelViewSet):
    serializer_class = AttendanceRecordSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["employee", "date", "status", "work_mode", "is_late"]
    search_fields = ["employee__first_name", "employee__last_name", "employee__employee_id"]
    ordering_fields = ["date", "check_in", "working_hours"]

    def get_queryset(self):
        user = self.request.user
        qs = AttendanceRecord.objects.select_related("employee", "employee__department", "shift")
        if user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_PAYROLL_ADMIN):
            return qs
        emp = get_employee_for_user(user)
        if not emp:
            return qs.none()
        if user.has_role(ROLE_MANAGER):
            return qs.filter(Q(employee=emp) | Q(employee__reporting_manager=emp))
        return qs.filter(employee=emp)

    def create(self, request, *args, **kwargs):
        if not request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
            self.permission_denied(request, message="Only HR Admin can create manual attendance entries.")
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        metrics = calculate_attendance_metrics(
            attendance_date=data["date"],
            check_in=data.get("check_in"),
            check_out=data.get("check_out"),
            shift=data.get("shift") or data["employee"].shift,
            work_mode=data.get("work_mode", "OFFICE"),
        )
        record, _ = AttendanceRecord.objects.update_or_create(
            employee=data["employee"],
            date=data["date"],
            defaults={
                "shift": data.get("shift") or data["employee"].shift,
                "work_mode": data.get("work_mode", "OFFICE"),
                "check_in": data.get("check_in"),
                "check_out": data.get("check_out"),
                "working_hours": metrics["working_hours"] if data.get("check_out") else data.get("working_hours", 0),
                "status": data.get("status") or metrics["status"],
                "is_late": metrics["is_late"],
                "late_minutes": metrics["late_minutes"],
                "early_departure": metrics["early_departure"],
                "early_departure_minutes": metrics["early_departure_minutes"],
                "is_manual_entry": True,
                "notes": data.get("notes", ""),
                "approved_by": request.user,
            },
        )
        return Response(AttendanceRecordSerializer(record).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        if not request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
            self.permission_denied(request, message="Only HR Admin can modify attendance records directly.")
        return super().update(request, *args, **kwargs)


class CheckInView(views.APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        emp = get_employee_for_user(request.user)
        if not emp:
            raise ValidationError("No employee profile linked to your account.")
        serializer = CheckInSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        record = perform_check_in(
            emp,
            work_mode=serializer.validated_data["work_mode"],
            notes=serializer.validated_data.get("notes", ""),
        )
        return Response(AttendanceRecordSerializer(record).data, status=status.HTTP_201_CREATED)


class CheckOutView(views.APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        emp = get_employee_for_user(request.user)
        if not emp:
            raise ValidationError("No employee profile linked to your account.")
        serializer = CheckOutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        record = perform_check_out(emp, notes=serializer.validated_data.get("notes", ""))
        return Response(AttendanceRecordSerializer(record).data)


class TodayAttendanceStatusView(views.APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        emp = get_employee_for_user(request.user)
        if not emp:
            return Response({"has_employee_profile": False, "record": None})
        today = timezone.localdate()
        record = AttendanceRecord.objects.filter(employee=emp, date=today).first()
        return Response(
            {
                "has_employee_profile": True,
                "date": today,
                "record": AttendanceRecordSerializer(record).data if record else None,
            }
        )


class AttendanceCalendarView(views.APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        today = timezone.localdate()
        month = int(request.query_params.get("month", today.month))
        year = int(request.query_params.get("year", today.year))
        emp_id = request.query_params.get("employee")

        emp = get_employee_for_user(request.user)
        if emp_id:
            target = Employee.objects.filter(id=emp_id).first()
            if not target:
                raise ValidationError("Employee not found.")
            if not (
                request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_PAYROLL_ADMIN)
                or (emp and emp.id == target.id)
                or is_manager_of_employee(request.user, target)
            ):
                self.permission_denied(request)
            emp = target
        if not emp:
            return Response({"records": [], "holidays": []})

        records = AttendanceRecord.objects.filter(
            employee=emp, date__year=year, date__month=month
        ).order_by("date")
        holidays = Holiday.objects.filter(date__year=year, date__month=month, is_active=True)
        return Response(
            {
                "month": month,
                "year": year,
                "employee_id": emp.id,
                "records": AttendanceRecordSerializer(records, many=True).data,
                "holidays": [{"id": h.id, "name": h.name, "date": h.date} for h in holidays],
            }
        )


class AttendanceCorrectionViewSet(viewsets.ModelViewSet):
    serializer_class = AttendanceCorrectionSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["status", "employee", "date"]

    def get_queryset(self):
        user = self.request.user
        qs = AttendanceCorrectionRequest.objects.select_related("employee", "reviewed_by")
        if user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
            return qs
        emp = get_employee_for_user(user)
        if not emp:
            return qs.none()
        if user.has_role(ROLE_MANAGER):
            return qs.filter(Q(employee=emp) | Q(employee__reporting_manager=emp))
        return qs.filter(employee=emp)

    def perform_create(self, serializer):
        emp = get_employee_for_user(self.request.user)
        if not emp:
            raise ValidationError("No employee profile linked to your account.")
        serializer.save(employee=emp)

    def _can_review(self, user, correction):
        if user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
            return True
        return is_manager_of_employee(user, correction.employee)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        correction = self.get_object()
        if not self._can_review(request.user, correction):
            self.permission_denied(request, message="Not authorized to approve this correction.")
        updated = approve_correction_request(
            correction,
            reviewer=request.user,
            review_notes=request.data.get("review_notes", ""),
            request=request,
        )
        return Response(AttendanceCorrectionSerializer(updated).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        correction = self.get_object()
        if not self._can_review(request.user, correction):
            self.permission_denied(request, message="Not authorized to reject this correction.")
        updated = reject_correction_request(
            correction,
            reviewer=request.user,
            review_notes=request.data.get("review_notes", ""),
            request=request,
        )
        return Response(AttendanceCorrectionSerializer(updated).data)


class WFHRequestViewSet(viewsets.ModelViewSet):
    serializer_class = WFHRequestSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["status", "employee"]

    def get_queryset(self):
        user = self.request.user
        qs = WFHRequest.objects.select_related("employee", "reviewed_by")
        if user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
            return qs
        emp = get_employee_for_user(user)
        if not emp:
            return qs.none()
        if user.has_role(ROLE_MANAGER):
            return qs.filter(Q(employee=emp) | Q(employee__reporting_manager=emp))
        return qs.filter(employee=emp)

    def perform_create(self, serializer):
        emp = get_employee_for_user(self.request.user)
        if not emp:
            raise ValidationError("No employee profile linked to your account.")
        serializer.save(employee=emp)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        wfh = self.get_object()
        if not (
            request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN)
            or is_manager_of_employee(request.user, wfh.employee)
        ):
            self.permission_denied(request)
        updated = review_wfh_request(
            wfh, approve=True, reviewer=request.user, review_notes=request.data.get("review_notes", "")
        )
        return Response(WFHRequestSerializer(updated).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        wfh = self.get_object()
        if not (
            request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN)
            or is_manager_of_employee(request.user, wfh.employee)
        ):
            self.permission_denied(request)
        updated = review_wfh_request(
            wfh, approve=False, reviewer=request.user, review_notes=request.data.get("review_notes", "")
        )
        return Response(WFHRequestSerializer(updated).data)


class AttendanceExportView(views.APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "sensitive_export"

    def get(self, request):
        if not request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_PAYROLL_ADMIN, ROLE_MANAGER):
            self.permission_denied(request)
        qs = AttendanceRecord.objects.select_related("employee", "employee__department").order_by("-date")
        if request.user.has_role(ROLE_MANAGER) and not request.user.has_role(
            ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_PAYROLL_ADMIN
        ):
            emp = get_employee_for_user(request.user)
            qs = qs.filter(Q(employee=emp) | Q(employee__reporting_manager=emp)) if emp else qs.none()

        month = request.query_params.get("month")
        year = request.query_params.get("year")
        if month:
            qs = qs.filter(date__month=month)
        if year:
            qs = qs.filter(date__year=year)

        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="attendance_report.csv"'
        writer = csv.writer(response)
        writer.writerow(
            ["Employee ID", "Name", "Department", "Date", "Mode", "Status", "Hours", "Late (min)", "Early Out (min)"]
        )
        for rec in qs:
            writer.writerow([
                sanitize_csv_cell(rec.employee.employee_id),
                sanitize_csv_cell(rec.employee.full_name),
                sanitize_csv_cell(rec.employee.department.name if rec.employee.department else ""),
                rec.date.isoformat(),
                sanitize_csv_cell(rec.work_mode),
                sanitize_csv_cell(rec.status),
                str(rec.working_hours),
                rec.late_minutes,
                rec.early_departure_minutes,
            ])
        return response
