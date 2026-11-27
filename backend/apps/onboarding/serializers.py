from rest_framework import serializers
from .models import OnboardingChecklist, OnboardingTask


class OnboardingTaskSerializer(serializers.ModelSerializer):
    completed_by_name = serializers.CharField(
        source="completed_by.full_name", read_only=True, default=""
    )

    class Meta:
        model = OnboardingTask
        fields = "__all__"
        read_only_fields = ["completed_by", "completed_at"]


class OnboardingChecklistSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    employee_code = serializers.CharField(source="employee.employee_id", read_only=True)
    department_name = serializers.CharField(source="employee.department.name", read_only=True, default="")
    buddy_name = serializers.CharField(source="buddy.full_name", read_only=True, default="")
    tasks = OnboardingTaskSerializer(many=True, read_only=True)
    progress_percent = serializers.SerializerMethodField()

    class Meta:
        model = OnboardingChecklist
        fields = [
            "id",
            "employee",
            "employee_name",
            "employee_code",
            "department_name",
            "status",
            "buddy",
            "buddy_name",
            "target_completion_date",
            "completed_at",
            "progress_percent",
            "tasks",
            "created_at",
        ]

    def get_progress_percent(self, obj):
        total = obj.tasks.count()
        if total == 0:
            return 0
        done = obj.tasks.filter(is_completed=True).count()
        return int(round((done / total) * 100))
