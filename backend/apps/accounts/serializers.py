from django.contrib.auth import authenticate
from django.utils import timezone
from rest_framework import serializers
from .models import PasswordResetToken, Permission, Role, User


class PermissionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Permission
        fields = ["id", "code", "name", "module", "description"]


class RoleSerializer(serializers.ModelSerializer):
    permissions = PermissionSerializer(many=True, read_only=True)
    permission_codes = serializers.ListField(
        child=serializers.CharField(), write_only=True, required=False
    )

    class Meta:
        model = Role
        fields = ["id", "code", "name", "description", "is_system", "permissions", "permission_codes"]

    def create(self, validated_data):
        perm_codes = validated_data.pop("permission_codes", [])
        role = super().create(validated_data)
        if perm_codes:
            role.permissions.set(Permission.objects.filter(code__in=perm_codes))
        return role

    def update(self, instance, validated_data):
        perm_codes = validated_data.pop("permission_codes", None)
        role = super().update(instance, validated_data)
        if perm_codes is not None:
            role.permissions.set(Permission.objects.filter(code__in=perm_codes))
        return role


class UserSummarySerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)
    role_codes = serializers.SerializerMethodField()
    permission_codes = serializers.SerializerMethodField()
    employee_id = serializers.SerializerMethodField()
    employee_code = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "phone",
            "avatar_url",
            "is_active",
            "must_change_password",
            "two_factor_enabled",
            "role_codes",
            "permission_codes",
            "employee_id",
            "employee_code",
            "last_login",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "email",
            "is_active",
            "must_change_password",
            "two_factor_enabled",
            "role_codes",
            "permission_codes",
            "employee_id",
            "employee_code",
            "last_login",
            "created_at",
        ]

    def get_role_codes(self, obj):
        return sorted(obj.role_codes)

    def get_permission_codes(self, obj):
        if obj.is_superuser or Role.SUPER_ADMIN in obj.role_codes:
            return sorted(Permission.objects.values_list("code", flat=True))
        return sorted(
            Permission.objects.filter(roles__users=obj).distinct().values_list("code", flat=True)
        )

    def get_employee_id(self, obj):
        emp = getattr(obj, "employee_profile", None)
        return emp.id if emp else None

    def get_employee_code(self, obj):
        emp = getattr(obj, "employee_profile", None)
        return emp.employee_id if emp else None


class UserAdminSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)
    role_codes = serializers.ListField(
        child=serializers.CharField(), required=False, write_only=True
    )
    assigned_roles = serializers.SerializerMethodField()
    password = serializers.CharField(write_only=True, required=False, min_length=8)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "phone",
            "is_active",
            "must_change_password",
            "password",
            "role_codes",
            "assigned_roles",
            "last_login",
            "created_at",
        ]

    def get_assigned_roles(self, obj):
        return sorted(obj.role_codes)

    def create(self, validated_data):
        role_codes = validated_data.pop("role_codes", [Role.EMPLOYEE])
        password = validated_data.pop("password", None)
        user = User.objects.create_user(password=password, **validated_data)
        from .services import set_user_roles

        set_user_roles(user, role_codes)
        return user

    def update(self, instance, validated_data):
        role_codes = validated_data.pop("role_codes", None)
        password = validated_data.pop("password", None)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        if password:
            instance.set_password(password)
            instance.last_password_change = timezone.now()
        instance.save()
        if role_codes is not None:
            from .services import set_user_roles

            set_user_roles(instance, role_codes)
        return instance


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        email = attrs.get("email", "").strip().lower()
        password = attrs.get("password")
        user = authenticate(email=email, password=password)
        if not user:
            raise serializers.ValidationError("Invalid email or password.")
        if not user.is_active:
            raise serializers.ValidationError("This account has been deactivated. Contact HR/Admin.")
        attrs["user"] = user
        return attrs


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=8)

    def validate_current_password(self, value):
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    token = serializers.UUIDField()
    new_password = serializers.CharField(write_only=True, min_length=8)

    def validate_token(self, value):
        try:
            token_obj = PasswordResetToken.objects.select_related("user").get(token=value)
        except PasswordResetToken.DoesNotExist as exc:
            raise serializers.ValidationError("Invalid password reset token.") from exc
        if not token_obj.is_valid:
            raise serializers.ValidationError("Password reset token has expired or already been used.")
        self.token_obj = token_obj
        return value
