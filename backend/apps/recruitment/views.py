from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from apps.accounts.permissions import ROLE_HR_ADMIN, ROLE_MANAGER, ROLE_SUPER_ADMIN, IsHRAdmin, get_employee_for_user
from .models import Candidate, Interview, JobOpening, OfferLetter
from .serializers import (
    CandidateSerializer,
    InterviewSerializer,
    JobOpeningSerializer,
    OfferLetterSerializer,
)
from .services import convert_candidate_to_employee


class JobOpeningViewSet(viewsets.ModelViewSet):
    queryset = JobOpening.objects.select_related(
        "department", "designation", "work_location", "hiring_manager"
    ).all()
    serializer_class = JobOpeningSerializer
    permission_classes = [IsHRAdmin]
    filterset_fields = ["status", "department", "employment_type"]
    search_fields = ["title", "code", "description"]


class CandidateViewSet(viewsets.ModelViewSet):
    queryset = Candidate.objects.select_related("job_opening", "converted_employee").all()
    serializer_class = CandidateSerializer
    permission_classes = [IsHRAdmin]
    filterset_fields = ["stage", "job_opening"]
    search_fields = ["first_name", "last_name", "email", "current_company"]

    @action(detail=True, methods=["post"])
    def convert(self, request, pk=None):
        candidate = self.get_object()
        employee, checklist = convert_candidate_to_employee(
            candidate,
            joining_date=request.data.get("joining_date"),
            work_email=request.data.get("work_email"),
            actor=request.user,
            request=request,
        )
        return Response(
            {
                "employee_id": employee.id,
                "employee_code": employee.employee_id,
                "checklist_id": checklist.id,
            },
            status=status.HTTP_201_CREATED,
        )


class InterviewViewSet(viewsets.ModelViewSet):
    serializer_class = InterviewSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["status", "candidate", "interviewer", "recommendation"]

    def get_queryset(self):
        user = self.request.user
        qs = Interview.objects.select_related("candidate", "interviewer")
        if user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
            return qs
        emp = get_employee_for_user(user)
        if emp and user.has_role(ROLE_MANAGER):
            return qs.filter(interviewer=emp)
        return qs.none()

    def create(self, request, *args, **kwargs):
        if not request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
            self.permission_denied(request)
        return super().create(request, *args, **kwargs)


class OfferLetterViewSet(viewsets.ModelViewSet):
    queryset = OfferLetter.objects.select_related("candidate", "designation", "work_location").all()
    serializer_class = OfferLetterSerializer
    permission_classes = [IsHRAdmin]
    filterset_fields = ["status"]

    def perform_create(self, serializer):
        serializer.save(issued_by=self.request.user)
