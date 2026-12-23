from rest_framework import serializers
from .models import AttendanceCorrectionRequest, AttendanceRecord, WFHRequest
from .services import parse_attendance_sessions


class AttendanceRecordSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    employee_code = serializers.CharField(source="employee.employee_id", read_only=True)
    department_name = serializers.CharField(source="employee.department.name", read_only=True, default="")
    shift_name = serializers.CharField(source="shift.name", read_only=True, default="")
    sessions = serializers.SerializerMethodField()
    break_minutes = serializers.SerializerMethodField()
    break_count = serializers.SerializerMethodField()
    notes = serializers.SerializerMethodField()

    class Meta:
        model = AttendanceRecord
        fields = [
            "id",
            "employee",
            "employee_name",
            "employee_code",
            "department_name",
            "date",
            "shift",
            "shift_name",
            "work_mode",
            "check_in",
            "check_out",
            "working_hours",
            "break_minutes",
            "break_count",
            "sessions",
            "status",
            "is_late",
            "late_minutes",
            "early_departure",
            "early_departure_minutes",
            "is_manual_entry",
            "notes",
            "approved_by",
            "created_at",
        ]
        read_only_fields = ["created_at", "approved_by"]

    def _parsed(self, obj):
        cache = getattr(obj, "_parsed_sessions_cache", None)
        if cache is None:
            cache = parse_attendance_sessions(obj)
            obj._parsed_sessions_cache = cache
        return cache

    def get_sessions(self, obj):
        return self._parsed(obj)["sessions"]

    def get_break_minutes(self, obj):
        return self._parsed(obj)["break_minutes"]

    def get_break_count(self, obj):
        return self._parsed(obj)["break_count"]

    def get_notes(self, obj):
        return self._parsed(obj)["clean_notes"]


class CheckInSerializer(serializers.Serializer):
    work_mode = serializers.ChoiceField(choices=AttendanceRecord.WORK_MODE_CHOICES, default="OFFICE")
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class CheckOutSerializer(serializers.Serializer):
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class AttendanceCorrectionSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    employee_code = serializers.CharField(source="employee.employee_id", read_only=True)
    reviewed_by_name = serializers.CharField(source="reviewed_by.full_name", read_only=True, default="")

    class Meta:
        model = AttendanceCorrectionRequest
        fields = [
            "id",
            "employee",
            "employee_name",
            "employee_code",
            "date",
            "attendance_record",
            "requested_check_in",
            "requested_check_out",
            "requested_work_mode",
            "reason",
            "status",
            "reviewed_by",
            "reviewed_by_name",
            "reviewed_at",
            "review_notes",
            "created_at",
        ]
        read_only_fields = ["employee", "status", "reviewed_by", "reviewed_at", "review_notes", "created_at"]

    def validate(self, attrs):
        check_in = attrs.get("requested_check_in")
        check_out = attrs.get("requested_check_out")
        if check_in and check_out and check_out < check_in:
            raise serializers.ValidationError("Requested check-out cannot be earlier than check-in.")
        return attrs


class WFHRequestSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    employee_code = serializers.CharField(source="employee.employee_id", read_only=True)
    reviewed_by_name = serializers.CharField(source="reviewed_by.full_name", read_only=True, default="")

    class Meta:
        model = WFHRequest
        fields = [
            "id",
            "employee",
            "employee_name",
            "employee_code",
            "start_date",
            "end_date",
            "reason",
            "status",
            "reviewed_by",
            "reviewed_by_name",
            "reviewed_at",
            "review_notes",
            "created_at",
        ]
        read_only_fields = ["employee", "status", "reviewed_by", "reviewed_at", "review_notes", "created_at"]

    def validate(self, attrs):
        if attrs["end_date"] < attrs["start_date"]:
            raise serializers.ValidationError("End date must be on or after start date.")
        return attrs
