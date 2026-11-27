from rest_framework import serializers
from .models import Timesheet


class TimesheetSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    employee_code = serializers.CharField(source="employee.employee_id", read_only=True)
    project_name = serializers.CharField(source="project.name", read_only=True)
    project_code = serializers.CharField(source="project.code", read_only=True)

    class Meta:
        model = Timesheet
        fields = "__all__"
        read_only_fields = ["employee", "status", "approved_by", "approved_at", "review_notes"]

    def validate_hours(self, value):
        if value <= 0 or value > 24:
            raise serializers.ValidationError("Hours must be between 0.01 and 24.00.")
        return value
