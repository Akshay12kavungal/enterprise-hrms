from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from apps.accounts.permissions import ROLE_HR_ADMIN, ROLE_SUPER_ADMIN, get_employee_for_user
from apps.employees.models import Employee
from .models import OnboardingChecklist, OnboardingTask
from .serializers import OnboardingChecklistSerializer, OnboardingTaskSerializer
from .services import create_default_onboarding_checklist, toggle_onboarding_task


class OnboardingChecklistViewSet(viewsets.ModelViewSet):
    serializer_class = OnboardingChecklistSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["status", "employee"]

    def get_queryset(self):
        user = self.request.user
        qs = OnboardingChecklist.objects.select_related("employee", "employee__department", "buddy").prefetch_related("tasks")
        if user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
            return qs
        emp = get_employee_for_user(user)
        if not emp:
            return qs.none()
        return qs.filter(employee=emp)

    def create(self, request, *args, **kwargs):
        if not request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
            self.permission_denied(request)
        emp = Employee.objects.get(pk=request.data["employee"])
        checklist = create_default_onboarding_checklist(emp, actor=request.user)
        return Response(OnboardingChecklistSerializer(checklist).data, status=status.HTTP_201_CREATED)


class OnboardingTaskViewSet(viewsets.ModelViewSet):
    serializer_class = OnboardingTaskSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        qs = OnboardingTask.objects.select_related("checklist", "checklist__employee")
        if user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
            return qs
        emp = get_employee_for_user(user)
        if not emp:
            return qs.none()
        return qs.filter(checklist__employee=emp)

    @action(detail=True, methods=["post"])
    def toggle(self, request, pk=None):
        task = self.get_object()
        updated = toggle_onboarding_task(task, request.user)
        return Response(OnboardingTaskSerializer(updated).data)
