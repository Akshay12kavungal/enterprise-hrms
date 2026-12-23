from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from apps.accounts.permissions import (
    ROLE_HR_ADMIN,
    ROLE_PAYROLL_ADMIN,
    ROLE_SUPER_ADMIN,
    get_employee_for_user,
    is_manager_of_employee,
)
from apps.audit.services import log_audit_event
from .models import (
    Employee,
    EmployeeDocument,
    EmployeeSensitiveProfile,
    HRRequest,
)
from .serializers import (
    EmergencyContactSerializer,
    EmployeeDetailSerializer,
    EmployeeDirectorySerializer,
    EmployeeDocumentSerializer,
    EmployeeSelfUpdateSerializer,
    EmployeeSensitiveProfileSerializer,
    EmploymentHistorySerializer,
    HRRequestEmployeeSerializer,
    HRRequestSerializer,
)
from .services import create_employee_with_account, record_employee_change


def _is_self_or_hr(user, employee: Employee) -> bool:
    if user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
        return True
    emp = get_employee_for_user(user)
    return bool(emp and emp.id == employee.id)


def _can_view_sensitive(user, employee: Employee) -> bool:
    if user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_PAYROLL_ADMIN):
        return True
    emp = get_employee_for_user(user)
    return bool(emp and emp.id == employee.id)


class EmployeeViewSet(viewsets.ModelViewSet):
    queryset = Employee.objects.select_related(
        "department", "designation", "reporting_manager", "work_location", "shift", "user"
    ).all()
    filterset_fields = ["department", "designation", "work_location", "status", "employment_type", "reporting_manager"]
    search_fields = ["employee_id", "first_name", "last_name", "work_email", "phone"]
    ordering_fields = ["employee_id", "first_name", "joining_date", "created_at"]

    def get_serializer_class(self):
        if self.action == "list":
            return EmployeeDirectorySerializer
        if self.action in ("update", "partial_update") and not self.request.user.has_role(
            ROLE_SUPER_ADMIN, ROLE_HR_ADMIN
        ):
            return EmployeeSelfUpdateSerializer
        return EmployeeDetailSerializer

    def create(self, request, *args, **kwargs):
        if not request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
            self.permission_denied(request, message="Only HR/Super Admin can create employees.")
        serializer = EmployeeDetailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        create_user_account = data.pop("create_user_account", True)
        initial_password = data.pop("initial_password", None) or None
        role_codes = data.pop("role_codes", None)
        employee = create_employee_with_account(
            validated_data=data,
            create_user_account=create_user_account,
            initial_password=initial_password,
            role_codes=role_codes,
            actor=request.user,
            request=request,
        )
        return Response(EmployeeDetailSerializer(employee).data, status=status.HTTP_201_CREATED)

    def retrieve(self, request, *args, **kwargs):
        employee = self.get_object()
        if _is_self_or_hr(request.user, employee) or is_manager_of_employee(request.user, employee):
            return Response(EmployeeDetailSerializer(employee).data)
        # Other employees only see public directory fields
        return Response(EmployeeDirectorySerializer(employee).data)

    def update(self, request, *args, **kwargs):
        employee = self.get_object()
        if request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
            return super().update(request, *args, **kwargs)
        own = get_employee_for_user(request.user)
        if own and own.id == employee.id:
            serializer = EmployeeSelfUpdateSerializer(employee, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(EmployeeDetailSerializer(employee).data)
        self.permission_denied(request, message="You cannot modify another employee's profile.")

    def destroy(self, request, *args, **kwargs):
        if not request.user.has_role(ROLE_SUPER_ADMIN):
            self.permission_denied(request, message="Only Super Admin can delete employee records.")
        return super().destroy(request, *args, **kwargs)

    @action(detail=True, methods=["get", "patch"], url_path="sensitive")
    def sensitive(self, request, pk=None):
        employee = self.get_object()
        if not _can_view_sensitive(request.user, employee):
            self.permission_denied(
                request, message="You do not have permission to access sensitive employee details."
            )
        profile, _ = EmployeeSensitiveProfile.objects.get_or_create(employee=employee)
        if request.method == "GET":
            reveal = str(request.query_params.get("reveal", "")).lower() in ("1", "true", "yes")
            log_audit_event(
                actor=request.user,
                module="employees",
                action="REVEAL" if reveal else "ACCESS",
                entity_type="EmployeeSensitiveProfile",
                entity_id=employee.id,
                description=(
                    f"Revealed unmasked sensitive profile of {employee.employee_id}"
                    if reveal
                    else f"Viewed masked sensitive profile of {employee.employee_id}"
                ),
                request=request,
            )
            return Response(EmployeeSensitiveProfileSerializer(profile, context={"reveal": reveal}).data)

        # Only Super Admin, Payroll Admin, HR Admin can edit sensitive KYC/bank
        if not request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_PAYROLL_ADMIN):
            self.permission_denied(request, message="Only HR or Payroll Admin can edit sensitive KYC/bank data.")
        serializer = EmployeeSensitiveProfileSerializer(profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        log_audit_event(
            actor=request.user,
            module="employees",
            action="UPDATE",
            entity_type="EmployeeSensitiveProfile",
            entity_id=employee.id,
            description=f"Updated sensitive profile of {employee.employee_id}",
            request=request,
        )
        return Response(serializer.data)

    @action(detail=True, methods=["get", "post"], url_path="emergency-contacts")
    def emergency_contacts(self, request, pk=None):
        employee = self.get_object()
        if not _is_self_or_hr(request.user, employee):
            self.permission_denied(request, message="Access denied to emergency contacts.")
        if request.method == "GET":
            return Response(EmergencyContactSerializer(employee.emergency_contacts.all(), many=True).data)
        serializer = EmergencyContactSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(employee=employee)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get", "post"], url_path="documents")
    def documents(self, request, pk=None):
        employee = self.get_object()
        if not _is_self_or_hr(request.user, employee):
            self.permission_denied(request, message="Access denied to employee documents.")
        if request.method == "GET":
            return Response(EmployeeDocumentSerializer(employee.documents.all(), many=True).data)
        serializer = EmployeeDocumentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        doc = serializer.save(employee=employee, uploaded_by=request.user)
        return Response(EmployeeDocumentSerializer(doc).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"], url_path=r"documents/(?P<doc_id>\d+)/download")
    def download_document(self, request, pk=None, doc_id=None):
        employee = self.get_object()
        if not _is_self_or_hr(request.user, employee):
            self.permission_denied(request, message="Access denied to employee documents.")
        doc = get_object_or_404(EmployeeDocument, id=doc_id, employee=employee)
        if not doc.file:
            return Response({"detail": "No file attached to this document."}, status=status.HTTP_404_NOT_FOUND)
        return FileResponse(
            doc.file.open("rb"),
            as_attachment=True,
            filename=doc.file.name.split("/")[-1],
        )

    @action(detail=True, methods=["post"], url_path=r"documents/(?P<doc_id>\d+)/verify")
    def verify_document(self, request, pk=None, doc_id=None):
        if not request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
            self.permission_denied(request, message="Only HR Admin can verify documents.")
        employee = self.get_object()
        doc = get_object_or_404(EmployeeDocument, id=doc_id, employee=employee)
        doc.is_verified = True
        doc.verified_by = request.user
        doc.save(update_fields=["is_verified", "verified_by"])
        return Response(EmployeeDocumentSerializer(doc).data)

    @action(detail=True, methods=["get", "post"], url_path="history")
    def history(self, request, pk=None):
        employee = self.get_object()
        if not (_is_self_or_hr(request.user, employee) or is_manager_of_employee(request.user, employee)):
            self.permission_denied(request, message="Access denied to employment history.")
        if request.method == "GET":
            return Response(EmploymentHistorySerializer(employee.employment_history.all(), many=True).data)
        if not request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
            self.permission_denied(request, message="Only HR Admin can record employment changes.")
        from apps.organization.models import Department, Designation, WorkLocation

        dept = Department.objects.filter(id=request.data.get("new_department_id")).first()
        desig = Designation.objects.filter(id=request.data.get("new_designation_id")).first()
        loc = WorkLocation.objects.filter(id=request.data.get("new_location_id")).first()
        history = record_employee_change(
            employee,
            event_type=request.data.get("event_type", "STATUS_CHANGE"),
            effective_date=request.data.get("effective_date") or timezone.localdate(),
            new_department=dept,
            new_designation=desig,
            new_location=loc,
            new_status=request.data.get("new_status"),
            notes=request.data.get("notes", ""),
            actor=request.user,
            request=request,
        )
        return Response(EmploymentHistorySerializer(history).data, status=status.HTTP_201_CREATED)


class HRRequestViewSet(viewsets.ModelViewSet):
    serializer_class = HRRequestSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["status", "category", "priority", "employee"]
    search_fields = ["title", "description"]

    def get_serializer_class(self):
        if self.request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_PAYROLL_ADMIN):
            return HRRequestSerializer
        return HRRequestEmployeeSerializer

    def get_queryset(self):
        user = self.request.user
        qs = HRRequest.objects.select_related("employee", "assigned_to")
        if user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_PAYROLL_ADMIN):
            return qs
        emp = get_employee_for_user(user)
        if not emp:
            return qs.none()
        return qs.filter(employee=emp)

    def perform_create(self, serializer):
        emp = get_employee_for_user(self.request.user)
        if not emp:
            from rest_framework.exceptions import ValidationError

            raise ValidationError("Your user account is not linked to an employee profile.")
        serializer.save(employee=emp)

    def perform_update(self, serializer):
        instance = self.get_object()
        user = self.request.user
        if not user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_PAYROLL_ADMIN):
            emp = get_employee_for_user(user)
            if not emp or instance.employee_id != emp.id:
                self.permission_denied(self.request, message="Cannot edit another employee's HR request.")
        status_val = serializer.validated_data.get("status")
        extra = {}
        if status_val in ("RESOLVED", "CLOSED") and not instance.resolved_at:
            extra["resolved_at"] = timezone.now()
        serializer.save(**extra)
