from rest_framework import viewsets
from rest_framework.permissions import SAFE_METHODS, IsAuthenticated
from apps.accounts.permissions import ROLE_HR_ADMIN, ROLE_MANAGER, ROLE_SUPER_ADMIN, get_employee_for_user
from .models import Project, ProjectAssignment
from .serializers import ProjectAssignmentSerializer, ProjectSerializer


class ProjectViewSet(viewsets.ModelViewSet):
    serializer_class = ProjectSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["status", "is_billable", "department"]
    search_fields = ["code", "name", "client_name"]

    def get_queryset(self):
        user = self.request.user
        qs = Project.objects.select_related("manager", "department").prefetch_related("assignments")
        if user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_MANAGER):
            return qs
        emp = get_employee_for_user(user)
        if not emp:
            return qs.none()
        return qs.filter(assignments__employee=emp).distinct()

    def check_permissions(self, request):
        super().check_permissions(request)
        if request.method not in SAFE_METHODS:
            if not request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_MANAGER):
                self.permission_denied(request)


class ProjectAssignmentViewSet(viewsets.ModelViewSet):
    serializer_class = ProjectAssignmentSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["project", "employee", "is_active"]

    def get_queryset(self):
        user = self.request.user
        qs = ProjectAssignment.objects.select_related("project", "employee")
        if user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_MANAGER):
            return qs
        emp = get_employee_for_user(user)
        if not emp:
            return qs.none()
        return qs.filter(employee=emp)

    def check_permissions(self, request):
        super().check_permissions(request)
        if request.method not in SAFE_METHODS:
            if not request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_MANAGER):
                self.permission_denied(request)
