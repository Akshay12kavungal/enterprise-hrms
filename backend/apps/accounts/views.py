from django.utils import timezone
from rest_framework import status, views, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView
from apps.audit.services import log_audit_event
from .models import Permission, Role, User
from .permissions import IsHRAdmin, IsSuperAdmin
from .serializers import (
    ChangePasswordSerializer,
    LoginSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    PermissionSerializer,
    RoleSerializer,
    UserAdminSerializer,
    UserSummarySerializer,
)
from .services import create_password_reset_token


class LoginView(views.APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth_login"

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        user.last_login = timezone.now()
        user.save(update_fields=["last_login"])
        refresh = RefreshToken.for_user(user)
        log_audit_event(
            actor=user,
            module="accounts",
            action="LOGIN",
            entity_type="User",
            entity_id=user.id,
            description=f"User {user.email} logged in.",
            request=request,
        )
        return Response(
            {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "user": UserSummarySerializer(user).data,
            },
            status=status.HTTP_200_OK,
        )


class LogoutView(views.APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        refresh_token = request.data.get("refresh")
        if refresh_token:
            try:
                token = RefreshToken(refresh_token)
                token.blacklist()
            except TokenError:
                pass
        log_audit_event(
            actor=request.user,
            module="accounts",
            action="LOGOUT",
            entity_type="User",
            entity_id=request.user.id,
            description=f"User {request.user.email} logged out.",
            request=request,
        )
        return Response({"detail": "Logged out successfully."}, status=status.HTTP_200_OK)


class CustomTokenRefreshView(TokenRefreshView):
    permission_classes = [AllowAny]


class MeView(views.APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSummarySerializer(request.user).data)

    def patch(self, request):
        serializer = UserSummarySerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class ChangePasswordView(views.APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = request.user
        user.set_password(serializer.validated_data["new_password"])
        user.must_change_password = False
        user.last_password_change = timezone.now()
        user.save(update_fields=["password", "must_change_password", "last_password_change"])
        log_audit_event(
            actor=user,
            module="accounts",
            action="UPDATE",
            entity_type="User",
            entity_id=user.id,
            description=f"User {user.email} changed password.",
            request=request,
        )
        return Response({"detail": "Password updated successfully."})


class PasswordResetRequestView(views.APIView):
    permission_classes = [AllowAny]
    throttle_scope = "password_reset"

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].strip().lower()
        user = User.objects.filter(email=email, is_active=True).first()
        if user:
            create_password_reset_token(user)
        return Response(
            {"detail": "If an active account exists for that email, reset instructions have been sent."}
        )


class PasswordResetConfirmView(views.APIView):
    permission_classes = [AllowAny]
    throttle_scope = "password_reset"

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        token_obj = serializer.token_obj
        user = token_obj.user
        user.set_password(serializer.validated_data["new_password"])
        user.must_change_password = False
        user.last_password_change = timezone.now()
        user.save(update_fields=["password", "must_change_password", "last_password_change"])
        token_obj.used_at = timezone.now()
        token_obj.save(update_fields=["used_at"])
        return Response({"detail": "Password has been reset successfully."})


class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.prefetch_related("roles").all()
    serializer_class = UserAdminSerializer
    filterset_fields = ["is_active", "roles__code"]
    search_fields = ["email", "first_name", "last_name"]
    ordering_fields = ["created_at", "email", "first_name"]

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsHRAdmin()]
        return [IsSuperAdmin()]

    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        user = self.get_object()
        user.is_active = True
        user.save(update_fields=["is_active"])
        log_audit_event(
            actor=request.user,
            module="accounts",
            action="STATUS_CHANGE",
            entity_type="User",
            entity_id=user.id,
            description=f"Activated account {user.email}",
            request=request,
        )
        return Response(UserAdminSerializer(user).data)

    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk=None):
        user = self.get_object()
        if user.id == request.user.id:
            return Response(
                {"detail": "You cannot deactivate your own active session account."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user.is_active = False
        user.save(update_fields=["is_active"])
        log_audit_event(
            actor=request.user,
            module="accounts",
            action="STATUS_CHANGE",
            entity_type="User",
            entity_id=user.id,
            description=f"Deactivated account {user.email}",
            request=request,
        )
        return Response(UserAdminSerializer(user).data)


class RoleViewSet(viewsets.ModelViewSet):
    queryset = Role.objects.prefetch_related("permissions").all()
    serializer_class = RoleSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsHRAdmin()]
        return [IsSuperAdmin()]


class PermissionViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Permission.objects.all()
    serializer_class = PermissionSerializer
    permission_classes = [IsSuperAdmin]
    pagination_class = None
