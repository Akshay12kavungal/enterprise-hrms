from rest_framework import serializers
from .models import (
    EmployeeSalary,
    PayrollItem,
    PayrollRun,
    Payslip,
    SalaryAdjustment,
    SalaryComponent,
    SalaryStructure,
    StatutoryRuleConfig,
)


class StatutoryRuleConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = StatutoryRuleConfig
        fields = "__all__"


class SalaryComponentSerializer(serializers.ModelSerializer):
    class Meta:
        model = SalaryComponent
        fields = [
            "id",
            "structure",
            "name",
            "code",
            "component_type",
            "calculation_type",
            "value",
            "is_taxable",
            "is_prorated",
            "display_order",
        ]
        read_only_fields = ["structure"]


class SalaryStructureSerializer(serializers.ModelSerializer):
    components = SalaryComponentSerializer(many=True, required=False)

    class Meta:
        model = SalaryStructure
        fields = ["id", "name", "code", "description", "is_active", "components", "created_at"]

    def create(self, validated_data):
        components_data = validated_data.pop("components", [])
        structure = SalaryStructure.objects.create(**validated_data)
        for comp in components_data:
            SalaryComponent.objects.create(structure=structure, **comp)
        return structure

    def update(self, instance, validated_data):
        components_data = validated_data.pop("components", None)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        instance.save()
        if components_data is not None:
            instance.components.all().delete()
            for comp in components_data:
                SalaryComponent.objects.create(structure=instance, **comp)
        return instance


class EmployeeSalarySerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    employee_code = serializers.CharField(source="employee.employee_id", read_only=True)
    structure_name = serializers.CharField(source="structure.name", read_only=True)

    class Meta:
        model = EmployeeSalary
        fields = [
            "id",
            "employee",
            "employee_name",
            "employee_code",
            "structure",
            "structure_name",
            "annual_ctc",
            "monthly_gross",
            "effective_from",
            "effective_to",
            "is_active",
            "component_overrides",
            "epf_applicable",
            "esi_applicable",
            "pt_applicable",
            "revision_reason",
            "approved_by",
            "created_at",
        ]
        read_only_fields = ["approved_by", "created_at"]


class SalaryAdjustmentSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    employee_code = serializers.CharField(source="employee.employee_id", read_only=True)

    class Meta:
        model = SalaryAdjustment
        fields = "__all__"
        read_only_fields = ["approved_by", "created_at"]


class PayrollItemSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    employee_code = serializers.CharField(source="employee.employee_id", read_only=True)
    department_name = serializers.CharField(source="employee.department.name", read_only=True, default="")

    class Meta:
        model = PayrollItem
        fields = "__all__"


class PayrollRunSerializer(serializers.ModelSerializer):
    items = PayrollItemSerializer(many=True, read_only=True)

    class Meta:
        model = PayrollRun
        fields = [
            "id",
            "month",
            "year",
            "title",
            "status",
            "total_gross",
            "total_deductions",
            "total_net",
            "employee_count",
            "processed_at",
            "processed_by",
            "approved_at",
            "approved_by",
            "locked_at",
            "locked_by",
            "reopened_at",
            "reopened_by",
            "reopen_reason",
            "items",
            "created_at",
        ]
        read_only_fields = [
            "status",
            "total_gross",
            "total_deductions",
            "total_net",
            "employee_count",
            "processed_at",
            "processed_by",
            "approved_at",
            "approved_by",
            "locked_at",
            "locked_by",
            "reopened_at",
            "reopened_by",
            "created_at",
        ]


class PayslipSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    employee_code = serializers.CharField(source="employee.employee_id", read_only=True)
    department_name = serializers.CharField(source="employee.department.name", read_only=True, default="")
    designation_title = serializers.CharField(source="employee.designation.title", read_only=True, default="")
    payroll_item_detail = PayrollItemSerializer(source="payroll_item", read_only=True)

    class Meta:
        model = Payslip
        fields = [
            "id",
            "payslip_number",
            "employee",
            "employee_name",
            "employee_code",
            "department_name",
            "designation_title",
            "month",
            "year",
            "is_published",
            "generated_at",
            "payroll_item_detail",
        ]
