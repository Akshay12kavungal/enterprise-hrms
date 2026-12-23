from django.db.models import Q
from django.utils import timezone
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from apps.accounts.permissions import (
    ROLE_HR_ADMIN,
    ROLE_MANAGER,
    ROLE_PAYROLL_ADMIN,
    ROLE_SUPER_ADMIN,
    IsHRAdmin,
    IsHRorPayrollAdmin,
    get_employee_for_user,
    is_manager_of_employee,
)
from apps.audit.services import log_audit_event
from apps.organization.models import CompanySettings
from .models import (
    ExitChecklistItem,
    ExitInterview,
    FullAndFinalSettlement,
    Resignation,
)
from .serializers import (
    ExitChecklistItemSerializer,
    ExitInterviewSerializer,
    FullAndFinalSettlementSerializer,
    ResignationSerializer,
)
from .services import complete_employee_exit, hr_approve_resignation


class ResignationViewSet(
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = ResignationSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["status", "employee"]

    def get_queryset(self):
        user = self.request.user
        qs = Resignation.objects.select_related(
            "employee", "employee__department", "employee__designation"
        ).prefetch_related("checklist_items")
        if user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_PAYROLL_ADMIN):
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
        if Resignation.objects.filter(employee=emp).exists():
            raise ValidationError("A resignation record already exists for your profile.")
        serializer.save(employee=emp, status="SUBMITTED")

    @action(detail=True, methods=["post"], url_path="manager-approve")
    def manager_approve(self, request, pk=None):
        res = self.get_object()
        if not (
            request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN)
            or is_manager_of_employee(request.user, res.employee)
        ):
            self.permission_denied(request)
        res.status = "MANAGER_APPROVED"
        res.manager_approved_by = request.user
        res.manager_approved_at = timezone.now()
        res.save()
        return Response(ResignationSerializer(res).data)

    @action(detail=True, methods=["post"], url_path="hr-approve")
    def hr_approve(self, request, pk=None):
        if not request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
            self.permission_denied(request)
        res = self.get_object()
        updated = hr_approve_resignation(
            res,
            hr_user=request.user,
            last_working_day=request.data.get("approved_last_working_day"),
            request=request,
        )
        return Response(ResignationSerializer(updated).data)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        if not request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
            self.permission_denied(request)
        res = self.get_object()
        updated = complete_employee_exit(res, hr_user=request.user, request=request)
        return Response(ResignationSerializer(updated).data)

    @action(detail=True, methods=["get"])
    def letters(self, request, pk=None):
        res = self.get_object()
        if res.status not in ("HR_APPROVED", "COMPLETED"):
            raise ValidationError(
                "Relieving and experience letters can only be generated after HR approval or exit completion."
            )
        company = CompanySettings.get_solo()
        emp = res.employee
        lwd = res.approved_last_working_day or res.proposed_last_working_day
        log_audit_event(
            actor=request.user,
            module="offboarding",
            action="ACCESS",
            entity_type="Resignation",
            entity_id=res.id,
            description=f"Generated relieving and experience letters for {emp.employee_id}",
            request=request,
        )
        return Response(
            {
                "employee_id": emp.employee_id,
                "employee_name": emp.full_name,
                "designation": emp.designation.title if emp.designation else "",
                "department": emp.department.name if emp.department else "",
                "joining_date": emp.joining_date,
                "last_working_day": lwd,
                "relieving_letter": (
                    f"To Whomsoever It May Concern,\n\nThis is to certify that {emp.full_name} "
                    f"({emp.employee_id}) was employed with {company.company_name} from "
                    f"{emp.joining_date} to {lwd} as {emp.designation.title if emp.designation else 'Employee'}. "
                    f"Their resignation has been accepted and they are relieved from duties effective {lwd}."
                ),
                "experience_letter": (
                    f"This certifies that {emp.full_name} served in the {emp.department.name if emp.department else 'Company'} "
                    f"department from {emp.joining_date} to {lwd}. During their tenure, their conduct and performance were commendable."
                ),
            }
        )


class ExitChecklistItemViewSet(viewsets.ModelViewSet):
    queryset = ExitChecklistItem.objects.all()
    serializer_class = ExitChecklistItemSerializer
    permission_classes = [IsHRAdmin]

    @action(detail=True, methods=["post"])
    def toggle(self, request, pk=None):
        item = self.get_object()
        item.is_completed = not item.is_completed
        item.completed_by = request.user if item.is_completed else None
        item.completed_at = timezone.now() if item.is_completed else None
        item.save()
        return Response(ExitChecklistItemSerializer(item).data)


class ExitInterviewViewSet(viewsets.ModelViewSet):
    queryset = ExitInterview.objects.all()
    serializer_class = ExitInterviewSerializer
    permission_classes = [IsHRAdmin]

    def perform_create(self, serializer):
        serializer.save(conducted_by=self.request.user)


class FullAndFinalSettlementViewSet(viewsets.ModelViewSet):
    queryset = FullAndFinalSettlement.objects.all()
    serializer_class = FullAndFinalSettlementSerializer
    permission_classes = [IsHRorPayrollAdmin]

    def perform_create(self, serializer):
        serializer.save(prepared_by=self.request.user)
