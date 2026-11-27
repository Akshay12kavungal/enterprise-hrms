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
    ReadOnlyOrHRAdmin,
    get_employee_for_user,
    is_manager_of_employee,
)
from .models import Goal, PerformanceCycle, PerformanceImprovementPlan, PerformanceReview
from .serializers import (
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


class PerformanceReviewViewSet(viewsets.ModelViewSet):
    serializer_class = PerformanceReviewSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["cycle", "employee", "status", "promotion_recommended"]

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
        emp = get_employee_for_user(request.user)
        if not (
            request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN)
            or (emp and review.reviewer_id == emp.id)
            or is_manager_of_employee(request.user, review.employee)
        ):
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
