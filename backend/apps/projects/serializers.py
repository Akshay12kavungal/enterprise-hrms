from rest_framework import serializers
from .models import Project, ProjectAssignment


class ProjectSerializer(serializers.ModelSerializer):
    manager_name = serializers.CharField(source="manager.full_name", read_only=True, default="")
    department_name = serializers.CharField(source="department.name", read_only=True, default="")
    member_count = serializers.SerializerMethodField()

    class Meta:
        model = Project
        fields = "__all__"

    def get_member_count(self, obj):
        return obj.assignments.filter(is_active=True).count()


class ProjectAssignmentSerializer(serializers.ModelSerializer):
    project_name = serializers.CharField(source="project.name", read_only=True)
    project_code = serializers.CharField(source="project.code", read_only=True)
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    employee_code = serializers.CharField(source="employee.employee_id", read_only=True)

    class Meta:
        model = ProjectAssignment
        fields = "__all__"
