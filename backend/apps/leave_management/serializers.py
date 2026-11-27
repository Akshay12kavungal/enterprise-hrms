from rest_framework import serializers
from .models import LeaveAuditLog, LeaveBalance, LeavePolicy, LeaveRequest, LeaveType


class LeaveTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = LeaveType
        fields = "__all__"


class LeavePolicySerializer(serializers.ModelSerializer):
    leave_type_name = serializers.CharField(source="leave_type.name", read_only=True)
    leave_type_code = serializers.CharField(source="leave_type.code", read_only=True)

    class Meta:
        model = LeavePolicy
        fields = [
            "id",
            "leave_type",
            "leave_type_name",
            "leave_type_code",
            "name",
            "annual_quota",
            "accrual_frequency",
            "accrual_amount",
            "max_carry_forward",
            "applicable_after_days",
            "applicable_employment_types",
            "is_active",
            "created_at",
        ]


class LeaveBalanceSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    employee_code = serializers.CharField(source="employee.employee_id", read_only=True)
    leave_type_name = serializers.CharField(source="leave_type.name", read_only=True)
    leave_type_code = serializers.CharField(source="leave_type.code", read_only=True)
    color = serializers.CharField(source="leave_type.color", read_only=True)
    available = serializers.DecimalField(max_digits=6, decimal_places=2, read_only=True)

    class Meta:
        model = LeaveBalance
        fields = [
            "id",
            "employee",
            "employee_name",
            "employee_code",
            "leave_type",
            "leave_type_name",
            "leave_type_code",
            "color",
            "year",
            "allocated",
            "carried_forward",
            "used",
            "pending",
            "lapsed",
            "available",
            "updated_at",
        ]


class LeaveAuditLogSerializer(serializers.ModelSerializer):
    actor_name = serializers.CharField(source="actor.full_name", read_only=True, default="System")

    class Meta:
        model = LeaveAuditLog
        fields = ["id", "action", "actor", "actor_name", "previous_status", "new_status", "notes", "created_at"]


class LeaveRequestSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    employee_code = serializers.CharField(source="employee.employee_id", read_only=True)
    department_name = serializers.CharField(source="employee.department.name", read_only=True, default="")
    leave_type_name = serializers.CharField(source="leave_type.name", read_only=True)
    leave_type_code = serializers.CharField(source="leave_type.code", read_only=True)
    reviewed_by_name = serializers.CharField(source="reviewed_by.full_name", read_only=True, default="")
    audit_trail = LeaveAuditLogSerializer(many=True, read_only=True)

    class Meta:
        model = LeaveRequest
        fields = [
            "id",
            "employee",
            "employee_name",
            "employee_code",
            "department_name",
            "leave_type",
            "leave_type_name",
            "leave_type_code",
            "start_date",
            "end_date",
            "is_half_day",
            "half_day_session",
            "total_days",
            "reason",
            "status",
            "reviewed_by",
            "reviewed_by_name",
            "reviewed_at",
            "review_notes",
            "is_hr_override",
            "override_reason",
            "audit_trail",
            "created_at",
        ]
        read_only_fields = [
            "employee",
            "total_days",
            "status",
            "reviewed_by",
            "reviewed_at",
            "review_notes",
            "is_hr_override",
            "override_reason",
            "created_at",
        ]
