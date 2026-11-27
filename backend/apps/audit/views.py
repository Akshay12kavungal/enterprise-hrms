from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated
from apps.accounts.permissions import ROLE_HR_ADMIN, ROLE_PAYROLL_ADMIN, ROLE_SUPER_ADMIN
from .models import AuditLog
from .serializers import AuditLogSerializer


class CanViewAuditLogs(IsAuthenticated):
    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        return request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_PAYROLL_ADMIN)


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AuditLogSerializer
    permission_classes = [CanViewAuditLogs]
    filterset_fields = ["module", "action", "entity_type", "actor"]
    search_fields = ["actor_email", "description", "entity_type", "entity_id"]
    ordering_fields = ["created_at", "module", "action"]

    def get_queryset(self):
        user = self.request.user
        qs = AuditLog.objects.select_related("actor")
        if user.has_role(ROLE_SUPER_ADMIN):
            return qs
        allowed_modules = set()
        if user.has_role(ROLE_HR_ADMIN):
            allowed_modules.update(["employees", "organization", "attendance", "leave", "recruitment", "onboarding", "performance", "assets", "offboarding"])
        if user.has_role(ROLE_PAYROLL_ADMIN):
            allowed_modules.update(["payroll", "employees"])
        return qs.filter(module__in=allowed_modules)
