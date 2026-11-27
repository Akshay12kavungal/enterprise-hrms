from rest_framework import serializers
from .models import (
    Announcement,
    CompanySettings,
    Department,
    Designation,
    Holiday,
    Shift,
    WorkLocation,
)


class CompanySettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompanySettings
        fields = "__all__"


class DepartmentSerializer(serializers.ModelSerializer):
    parent_name = serializers.CharField(source="parent.name", read_only=True, default=None)
    head_name = serializers.CharField(source="head.full_name", read_only=True, default=None)
    employee_count = serializers.IntegerField(source="employees.count", read_only=True)

    class Meta:
        model = Department
        fields = [
            "id",
            "name",
            "code",
            "description",
            "parent",
            "parent_name",
            "head",
            "head_name",
            "employee_count",
            "is_active",
            "created_at",
            "updated_at",
        ]


class DesignationSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True, default=None)

    class Meta:
        model = Designation
        fields = [
            "id",
            "title",
            "code",
            "level",
            "grade",
            "department",
            "department_name",
            "description",
            "is_active",
            "created_at",
        ]


class WorkLocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = WorkLocation
        fields = "__all__"


class ShiftSerializer(serializers.ModelSerializer):
    class Meta:
        model = Shift
        fields = "__all__"


class HolidaySerializer(serializers.ModelSerializer):
    location_name = serializers.CharField(source="location.name", read_only=True, default="All Locations")

    class Meta:
        model = Holiday
        fields = [
            "id",
            "name",
            "date",
            "holiday_type",
            "location",
            "location_name",
            "description",
            "is_active",
        ]


class AnnouncementSerializer(serializers.ModelSerializer):
    created_by_name = serializers.CharField(source="created_by.full_name", read_only=True, default="HR Team")

    class Meta:
        model = Announcement
        fields = [
            "id",
            "title",
            "content",
            "category",
            "is_pinned",
            "published_at",
            "expires_at",
            "created_by",
            "created_by_name",
        ]
        read_only_fields = ["created_by", "published_at"]
