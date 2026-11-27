from rest_framework import serializers
from .models import Asset, AssetAssignment, AssetMaintenanceLog


class AssetSerializer(serializers.ModelSerializer):
    location_name = serializers.CharField(source="location.name", read_only=True, default="")
    current_assignee = serializers.SerializerMethodField()

    class Meta:
        model = Asset
        fields = "__all__"

    def get_current_assignee(self, obj):
        active = obj.assignments.filter(status="ASSIGNED").select_related("employee").first()
        if active:
            return {"employee_id": active.employee_id, "employee_code": active.employee.employee_id, "name": active.employee.full_name}
        return None


class AssetAssignmentSerializer(serializers.ModelSerializer):
    asset_tag = serializers.CharField(source="asset.asset_tag", read_only=True)
    asset_name = serializers.CharField(source="asset.name", read_only=True)
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    employee_code = serializers.CharField(source="employee.employee_id", read_only=True)

    class Meta:
        model = AssetAssignment
        fields = "__all__"
        read_only_fields = ["status", "return_date", "assigned_by", "returned_to", "created_at"]


class AssetMaintenanceLogSerializer(serializers.ModelSerializer):
    asset_tag = serializers.CharField(source="asset.asset_tag", read_only=True)

    class Meta:
        model = AssetMaintenanceLog
        fields = "__all__"
