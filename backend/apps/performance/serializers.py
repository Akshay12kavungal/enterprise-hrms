from rest_framework import serializers
from .models import Goal, PerformanceCycle, PerformanceImprovementPlan, PerformanceReview


class PerformanceCycleSerializer(serializers.ModelSerializer):
    class Meta:
        model = PerformanceCycle
        fields = "__all__"


class GoalSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    cycle_name = serializers.CharField(source="cycle.name", read_only=True, default="")

    class Meta:
        model = Goal
        fields = "__all__"


class GoalEmployeeProgressSerializer(serializers.ModelSerializer):
    class Meta:
        model = Goal
        fields = ["progress_percent", "status"]


class PerformanceReviewSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    employee_code = serializers.CharField(source="employee.employee_id", read_only=True)
    department_name = serializers.CharField(source="employee.department.name", read_only=True, default="")
    reviewer_name = serializers.CharField(source="reviewer.full_name", read_only=True, default="")
    cycle_name = serializers.CharField(source="cycle.name", read_only=True)

    class Meta:
        model = PerformanceReview
        fields = "__all__"


class PerformanceImprovementPlanSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    manager_name = serializers.CharField(source="manager.full_name", read_only=True, default="")

    class Meta:
        model = PerformanceImprovementPlan
        fields = "__all__"
