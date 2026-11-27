from django.db import transaction
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from apps.accounts.permissions import ROLE_HR_ADMIN, ROLE_SUPER_ADMIN, IsHRAdmin, ReadOnlyOrHRAdmin, get_employee_for_user
from apps.audit.services import log_audit_event
from .models import Asset, AssetAssignment, AssetMaintenanceLog
from .serializers import (
    AssetAssignmentSerializer,
    AssetMaintenanceLogSerializer,
    AssetSerializer,
)


class AssetViewSet(viewsets.ModelViewSet):
    queryset = Asset.objects.select_related("location").prefetch_related("assignments__employee").all()
    serializer_class = AssetSerializer
    permission_classes = [ReadOnlyOrHRAdmin]
    filterset_fields = ["category", "status", "condition", "location"]
    search_fields = ["asset_tag", "name", "serial_number", "brand", "model_name"]


class AssetAssignmentViewSet(viewsets.ModelViewSet):
    serializer_class = AssetAssignmentSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["status", "employee", "asset"]

    def get_queryset(self):
        user = self.request.user
        qs = AssetAssignment.objects.select_related("asset", "employee")
        if user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
            return qs
        emp = get_employee_for_user(user)
        if not emp:
            return qs.none()
        return qs.filter(employee=emp)

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        if not request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
            self.permission_denied(request)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        asset = Asset.objects.select_for_update().get(pk=serializer.validated_data["asset"].id)
        if asset.status != "AVAILABLE":
            raise ValidationError(f"Asset {asset.asset_tag} is currently {asset.status} and cannot be assigned.")
        assignment = serializer.save(assigned_by=request.user, status="ASSIGNED")
        asset.status = "ASSIGNED"
        asset.save(update_fields=["status"])
        log_audit_event(
            actor=request.user,
            module="assets",
            action="CREATE",
            entity_type="AssetAssignment",
            entity_id=assignment.id,
            description=f"Assigned asset {asset.asset_tag} to {assignment.employee.employee_id}",
            request=request,
        )
        return Response(AssetAssignmentSerializer(assignment).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="return-asset")
    @transaction.atomic
    def return_asset(self, request, pk=None):
        if not request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
            self.permission_denied(request)
        assignment = self.get_object()
        if assignment.status == "RETURNED":
            raise ValidationError("Asset has already been returned.")
        condition = request.data.get("condition_on_return", "GOOD")
        assignment.status = "RETURNED"
        assignment.return_date = request.data.get("return_date") or timezone.localdate()
        assignment.condition_on_return = condition
        assignment.returned_to = request.user
        if request.data.get("notes"):
            assignment.notes = f"{assignment.notes}\nReturn: {request.data['notes']}".strip()
        assignment.save()

        asset = assignment.asset
        asset.condition = condition
        asset.status = "MAINTENANCE" if condition == "DAMAGED" else "AVAILABLE"
        asset.save(update_fields=["condition", "status"])
        log_audit_event(
            actor=request.user,
            module="assets",
            action="UPDATE",
            entity_type="AssetAssignment",
            entity_id=assignment.id,
            description=f"Returned asset {asset.asset_tag} from {assignment.employee.employee_id}",
            request=request,
        )
        return Response(AssetAssignmentSerializer(assignment).data)


class AssetMaintenanceViewSet(viewsets.ModelViewSet):
    queryset = AssetMaintenanceLog.objects.select_related("asset").all()
    serializer_class = AssetMaintenanceLogSerializer
    permission_classes = [IsHRAdmin]
    filterset_fields = ["asset", "resolved"]
