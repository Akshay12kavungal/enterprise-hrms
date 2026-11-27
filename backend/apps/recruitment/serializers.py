from rest_framework import serializers
from .models import Candidate, Interview, JobOpening, OfferLetter


class JobOpeningSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True, default="")
    designation_title = serializers.CharField(source="designation.title", read_only=True, default="")
    location_name = serializers.CharField(source="work_location.name", read_only=True, default="")
    hiring_manager_name = serializers.CharField(
        source="hiring_manager.full_name", read_only=True, default=""
    )
    candidate_count = serializers.IntegerField(source="candidates.count", read_only=True)

    class Meta:
        model = JobOpening
        fields = "__all__"


class InterviewSerializer(serializers.ModelSerializer):
    candidate_name = serializers.CharField(source="candidate.full_name", read_only=True)
    interviewer_name = serializers.CharField(source="interviewer.full_name", read_only=True, default="")

    class Meta:
        model = Interview
        fields = "__all__"


class OfferLetterSerializer(serializers.ModelSerializer):
    candidate_name = serializers.CharField(source="candidate.full_name", read_only=True)
    designation_title = serializers.CharField(source="designation.title", read_only=True, default="")

    class Meta:
        model = OfferLetter
        fields = "__all__"
        read_only_fields = ["issued_by", "issued_at"]


class CandidateSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)
    job_title = serializers.CharField(source="job_opening.title", read_only=True)
    job_code = serializers.CharField(source="job_opening.code", read_only=True)
    converted_employee_code = serializers.CharField(
        source="converted_employee.employee_id", read_only=True, default=None
    )

    class Meta:
        model = Candidate
        fields = "__all__"
        read_only_fields = ["converted_employee", "created_at", "updated_at"]
