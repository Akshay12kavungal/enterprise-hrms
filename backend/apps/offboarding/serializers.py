from rest_framework import serializers
from .models import (
    ExitChecklistItem,
    ExitInterview,
    FullAndFinalSettlement,
    Resignation,
)


class ExitChecklistItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExitChecklistItem
        fields = "__all__"


class ExitInterviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExitInterview
        fields = "__all__"
        read_only_fields = ["conducted_by"]


class FullAndFinalSettlementSerializer(serializers.ModelSerializer):
    class Meta:
        model = FullAndFinalSettlement
        fields = "__all__"
        read_only_fields = ["net_settlement", "prepared_by"]


class ResignationSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    employee_code = serializers.CharField(source="employee.employee_id", read_only=True)
    department_name = serializers.CharField(source="employee.department.name", read_only=True, default="")
    notice_period_days = serializers.IntegerField(source="employee.notice_period_days", read_only=True)
    checklist_items = ExitChecklistItemSerializer(many=True, read_only=True)
    exit_interview = ExitInterviewSerializer(read_only=True)
    fnf_settlement = FullAndFinalSettlementSerializer(read_only=True)

    class Meta:
        model = Resignation
        fields = "__all__"
        read_only_fields = [
            "employee",
            "status",
            "manager_approved_by",
            "manager_approved_at",
            "hr_approved_by",
            "hr_approved_at",
        ]
