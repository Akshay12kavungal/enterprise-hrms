from django.db.models import Q
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from apps.accounts.permissions import (
    ROLE_HR_ADMIN,
    ROLE_MANAGER,
    ROLE_SUPER_ADMIN,
    IsHRAdmin,
    ReadOnlyOrHRAdmin,
    get_employee_for_user,
    is_manager_of_employee,
)
from .models import Goal, PerformanceCycle, PerformanceImprovementPlan, PerformanceReview
from .serializers import (
    GoalEmployeeProgressSerializer,
    GoalSerializer,
    PerformanceCycleSerializer,
    PerformanceImprovementPlanSerializer,
    PerformanceReviewSerializer,
)


class PerformanceCycleViewSet(viewsets.ModelViewSet):
    queryset = PerformanceCycle.objects.all()
    serializer_class = PerformanceCycleSerializer
    permission_classes = [ReadOnlyOrHRAdmin]


class GoalViewSet(viewsets.ModelViewSet):
    serializer_class = GoalSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["employee", "cycle", "status"]

    def get_queryset(self):
        user = self.request.user
        qs = Goal.objects.select_related("employee", "cycle")
        if user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
            return qs
        emp = get_employee_for_user(user)
        if not emp:
            return qs.none()
        if user.has_role(ROLE_MANAGER):
            return qs.filter(Q(employee=emp) | Q(employee__reporting_manager=emp))
        return qs.filter(employee=emp)

    def _is_hr_or_manager_of(self, user, target_employee) -> bool:
        return user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN) or is_manager_of_employee(
            user, target_employee
        )

    def perform_create(self, serializer):
        user = self.request.user
        target_employee = serializer.validated_data.get("employee")
        if not self._is_hr_or_manager_of(user, target_employee):
            emp = get_employee_for_user(user)
            if not emp or target_employee.id != emp.id:
                self.permission_denied(
                    self.request, message="Only HR Admin or the assigned manager can create goals for this employee."
                )
        serializer.save()

    def update(self, request, *args, **kwargs):
        goal = self.get_object()
        if self._is_hr_or_manager_of(request.user, goal.employee):
            return super().update(request, *args, **kwargs)
        emp = get_employee_for_user(request.user)
        if not emp or goal.employee_id != emp.id:
            self.permission_denied(request, message="You cannot modify another employee's goal.")
        serializer = GoalEmployeeProgressSerializer(goal, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(GoalSerializer(goal).data)

    def destroy(self, request, *args, **kwargs):
        goal = self.get_object()
        if not self._is_hr_or_manager_of(request.user, goal.employee):
            self.permission_denied(
                request, message="Only HR Admin or the assigned manager can delete goals."
            )
        return super().destroy(request, *args, **kwargs)


class PerformanceReviewViewSet(viewsets.ModelViewSet):
    serializer_class = PerformanceReviewSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["cycle", "employee", "status", "promotion_recommended"]

    def get_permissions(self):
        if self.action in ("create", "destroy"):
            return [IsHRAdmin()]
        return [IsAuthenticated()]

    def get_queryset(self):
        user = self.request.user
        qs = PerformanceReview.objects.select_related(
            "cycle", "employee", "employee__department", "reviewer"
        )
        if user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
            return qs
        emp = get_employee_for_user(user)
        if not emp:
            return qs.none()
        if user.has_role(ROLE_MANAGER):
            return qs.filter(Q(employee=emp) | Q(reviewer=emp) | Q(employee__reporting_manager=emp))
        return qs.filter(employee=emp)

    def _can_manage_review(self, user, review) -> bool:
        if user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
            return True
        emp = get_employee_for_user(user)
        return bool(
            (emp and review.reviewer_id == emp.id)
            or is_manager_of_employee(user, review.employee)
        )

    def update(self, request, *args, **kwargs):
        review = self.get_object()
        if not self._can_manage_review(request.user, review):
            self.permission_denied(
                request,
                message="Only HR Admin or the assigned reviewer can modify this review. Use submit-self for self-assessments.",
            )
        return super().update(request, *args, **kwargs)

    @action(detail=True, methods=["post"], url_path="submit-self")
    def submit_self(self, request, pk=None):
        review = self.get_object()
        emp = get_employee_for_user(request.user)
        if not (request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN) or (emp and emp.id == review.employee_id)):
            self.permission_denied(request)
        review.self_assessment = request.data.get("self_assessment", review.self_assessment)
        review.self_rating = request.data.get("self_rating", review.self_rating)
        review.self_submitted_at = timezone.now()
        review.status = "MANAGER_PENDING"
        review.save()
        return Response(PerformanceReviewSerializer(review).data)

    @action(detail=True, methods=["post"], url_path="submit-manager")
    def submit_manager(self, request, pk=None):
        review = self.get_object()
        if not self._can_manage_review(request.user, review):
            self.permission_denied(request)
        review.manager_feedback = request.data.get("manager_feedback", review.manager_feedback)
        review.manager_rating = request.data.get("manager_rating", review.manager_rating)
        review.final_rating = request.data.get("final_rating", review.manager_rating)
        review.promotion_recommended = bool(request.data.get("promotion_recommended", review.promotion_recommended))
        review.salary_revision_recommended_percent = request.data.get(
            "salary_revision_recommended_percent", review.salary_revision_recommended_percent
        )
        review.status = "COMPLETED"
        review.completed_at = timezone.now()
        review.save()
        return Response(PerformanceReviewSerializer(review).data)


class PIPViewSet(viewsets.ModelViewSet):
    serializer_class = PerformanceImprovementPlanSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["employee", "status"]

    def get_permissions(self):
        if self.action == "destroy":
            return [IsHRAdmin()]
        return [IsAuthenticated()]

    def get_queryset(self):
        user = self.request.user
        qs = PerformanceImprovementPlan.objects.select_related("employee", "manager")
        if user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
            return qs
        emp = get_employee_for_user(user)
        if not emp:
            return qs.none()
        if user.has_role(ROLE_MANAGER):
            return qs.filter(Q(employee=emp) | Q(manager=emp) | Q(employee__reporting_manager=emp))
        return qs.filter(employee=emp)

    def _can_manage_pip(self, user, target_employee, pip_manager_id=None) -> bool:
        if user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
            return True
        emp = get_employee_for_user(user)
        return bool(
            (emp and pip_manager_id and pip_manager_id == emp.id)
            or is_manager_of_employee(user, target_employee)
        )

    def perform_create(self, serializer):
        target_employee = serializer.validated_data.get("employee")
        if not self._can_manage_pip(self.request.user, target_employee):
            self.permission_denied(
                self.request, message="Only HR Admin or the employee's manager can create a PIP."
            )
        serializer.save()

    def update(self, request, *args, **kwargs):
        pip = self.get_object()
        if not self._can_manage_pip(request.user, pip.employee, pip.manager_id):
            self.permission_denied(
                request, message="Only HR Admin or the assigned manager can update a PIP."
            )
        return super().update(request, *args, **kwargs)
