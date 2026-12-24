from rest_framework import serializers
from config.security import mask_pii
from .models import (
    EmergencyContact,
    Employee,
    EmployeeDocument,
    EmployeeSensitiveProfile,
    EmploymentHistory,
    HRRequest,
)


class EmployeeDirectorySerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True, default="")
    designation_title = serializers.CharField(source="designation.title", read_only=True, default="")
    location_name = serializers.CharField(source="work_location.name", read_only=True, default="")
    shift_name = serializers.CharField(source="shift.name", read_only=True, default="")
    reporting_manager_name = serializers.CharField(
        source="reporting_manager.full_name", read_only=True, default=""
    )

    class Meta:
        model = Employee
        fields = [
            "id",
            "employee_id",
            "first_name",
            "middle_name",
            "last_name",
            "full_name",
            "work_email",
            "phone",
            "avatar_url",
            "department",
            "department_name",
            "designation",
            "designation_title",
            "reporting_manager",
            "reporting_manager_name",
            "work_location",
            "location_name",
            "shift",
            "shift_name",
            "employment_type",
            "status",
            "joining_date",
        ]


class EmployeeDetailSerializer(EmployeeDirectorySerializer):
    create_user_account = serializers.BooleanField(write_only=True, default=True, required=False)
    initial_password = serializers.CharField(write_only=True, required=False, allow_blank=True)
    role_codes = serializers.ListField(
        child=serializers.CharField(), write_only=True, required=False
    )

    class Meta(EmployeeDirectorySerializer.Meta):
        fields = EmployeeDirectorySerializer.Meta.fields + [
            "user",
            "personal_email",
            "date_of_birth",
            "gender",
            "marital_status",
            "blood_group",
            "current_address",
            "permanent_address",
            "bio",
            "skills",
            "confirmation_date",
            "probation_end_date",
            "exit_date",
            "notice_period_days",
            "created_at",
            "updated_at",
            "create_user_account",
            "initial_password",
            "role_codes",
        ]
        extra_kwargs = {
            "employee_id": {"required": False, "allow_blank": True},
        }


class EmployeeSelfUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Employee
        fields = [
            "personal_email",
            "phone",
            "marital_status",
            "blood_group",
            "current_address",
            "permanent_address",
            "bio",
            "skills",
            "avatar_url",
        ]


class EmployeeSensitiveProfileSerializer(serializers.ModelSerializer):
    MASKED_FIELDS = ("bank_account_number", "pan_number", "aadhaar_number", "passport_number")

    class Meta:
        model = EmployeeSensitiveProfile
        fields = [
            "id",
            "employee",
            "bank_name",
            "bank_branch",
            "bank_account_number",
            "ifsc_code",
            "pan_number",
            "aadhaar_number",
            "uan_number",
            "pf_number",
            "esi_number",
            "passport_number",
            "tax_regime",
            "updated_at",
        ]
        read_only_fields = ["employee", "updated_at"]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if not self.context.get("reveal", False):
            for field in self.MASKED_FIELDS:
                if data.get(field):
                    data[field] = mask_pii(data[field], visible_tail=4)
        return data

    def update(self, instance, validated_data):
        # Never overwrite stored secrets with unchanged masked placeholder values.
        for field in self.MASKED_FIELDS:
            val = validated_data.get(field)
            if isinstance(val, str) and "*" in val:
                validated_data.pop(field, None)
        return super().update(instance, validated_data)


class EmergencyContactSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmergencyContact
        fields = "__all__"
        read_only_fields = ["employee"]


class EmployeeDocumentSerializer(serializers.ModelSerializer):
    verified_by_name = serializers.CharField(source="verified_by.full_name", read_only=True, default="")
    uploaded_by_name = serializers.CharField(source="uploaded_by.full_name", read_only=True, default="")

    class Meta:
        model = EmployeeDocument
        fields = [
            "id",
            "employee",
            "title",
            "document_type",
            "file",
            "file_url",
            "is_verified",
            "verified_by",
            "verified_by_name",
            "uploaded_by",
            "uploaded_by_name",
            "expiry_date",
            "notes",
            "created_at",
        ]
        read_only_fields = ["employee", "is_verified", "verified_by", "uploaded_by", "created_at"]

    def validate_file(self, value):
        if value is None:
            return value
        name = (value.name or "").lower()
        allowed_exts = (".pdf", ".docx", ".doc", ".png", ".jpg", ".jpeg", ".txt")
        if not name.endswith(allowed_exts):
            raise serializers.ValidationError(
                "Only PDF, DOC, DOCX, PNG, JPG, JPEG, and TXT files are supported."
            )
        if value.size > 10 * 1024 * 1024:
            raise serializers.ValidationError("File size must not exceed 10 MB.")
        content_type = (getattr(value, "content_type", "") or "").lower()
        allowed_mimes = {
            "application/pdf",
            "application/msword",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "image/png",
            "image/jpeg",
            "text/plain",
        }
        if content_type and content_type not in allowed_mimes:
            raise serializers.ValidationError(f"Unsupported file MIME type: {content_type}.")
        import os
        from config.security import validate_file_signature

        _, ext = os.path.splitext(name)
        valid_sig, sig_err = validate_file_signature(value, ext)
        if not valid_sig:
            raise serializers.ValidationError(sig_err)
        return value


class EmploymentHistorySerializer(serializers.ModelSerializer):
    recorded_by_name = serializers.CharField(source="recorded_by.full_name", read_only=True, default="")

    class Meta:
        model = EmploymentHistory
        fields = "__all__"
        read_only_fields = ["employee", "recorded_by", "created_at"]


class HRRequestSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    employee_code = serializers.CharField(source="employee.employee_id", read_only=True)
    assigned_to_name = serializers.CharField(source="assigned_to.full_name", read_only=True, default="")

    class Meta:
        model = HRRequest
        fields = [
            "id",
            "employee",
            "employee_name",
            "employee_code",
            "title",
            "category",
            "priority",
            "description",
            "status",
            "assigned_to",
            "assigned_to_name",
            "resolution_notes",
            "resolved_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["employee", "resolved_at", "created_at", "updated_at"]


class HRRequestEmployeeSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    employee_code = serializers.CharField(source="employee.employee_id", read_only=True)
    assigned_to_name = serializers.CharField(source="assigned_to.full_name", read_only=True, default="")

    class Meta:
        model = HRRequest
        fields = [
            "id",
            "employee",
            "employee_name",
            "employee_code",
            "title",
            "category",
            "priority",
            "description",
            "status",
            "assigned_to",
            "assigned_to_name",
            "resolution_notes",
            "resolved_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "employee",
            "status",
            "assigned_to",
            "resolution_notes",
            "resolved_at",
            "created_at",
            "updated_at",
        ]
