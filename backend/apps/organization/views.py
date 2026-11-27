from rest_framework import views, viewsets
from rest_framework.permissions import SAFE_METHODS, IsAuthenticated
from rest_framework.response import Response
from apps.accounts.permissions import ROLE_HR_ADMIN, ROLE_SUPER_ADMIN, ReadOnlyOrHRAdmin
from apps.audit.services import log_audit_event
from .models import (
    Announcement,
    CompanySettings,
    Department,
    Designation,
    Holiday,
    Shift,
    WorkLocation,
)
from .serializers import (
    AnnouncementSerializer,
    CompanySettingsSerializer,
    DepartmentSerializer,
    DesignationSerializer,
    HolidaySerializer,
    ShiftSerializer,
    WorkLocationSerializer,
)


class CompanySettingsView(views.APIView):
    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [IsAuthenticated()]
        return [IsAuthenticated()]

    def get(self, request):
        settings_obj = CompanySettings.get_solo()
        return Response(CompanySettingsSerializer(settings_obj).data)

    def patch(self, request):
        if not request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
            self.permission_denied(request, message="Only Super Admin or HR Admin can update company settings.")
        settings_obj = CompanySettings.get_solo()
        serializer = CompanySettingsSerializer(settings_obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        log_audit_event(
            actor=request.user,
            module="organization",
            action="UPDATE",
            entity_type="CompanySettings",
            entity_id=settings_obj.id,
            description="Updated company settings",
            request=request,
        )
        return Response(serializer.data)


class DepartmentViewSet(viewsets.ModelViewSet):
    queryset = Department.objects.select_related("parent", "head").all()
    serializer_class = DepartmentSerializer
    permission_classes = [ReadOnlyOrHRAdmin]
    filterset_fields = ["is_active", "parent"]
    search_fields = ["name", "code"]


class DesignationViewSet(viewsets.ModelViewSet):
    queryset = Designation.objects.select_related("department").all()
    serializer_class = DesignationSerializer
    permission_classes = [ReadOnlyOrHRAdmin]
    filterset_fields = ["is_active", "department", "level"]
    search_fields = ["title", "code", "grade"]


class WorkLocationViewSet(viewsets.ModelViewSet):
    queryset = WorkLocation.objects.all()
    serializer_class = WorkLocationSerializer
    permission_classes = [ReadOnlyOrHRAdmin]
    filterset_fields = ["is_active", "city", "country"]
    search_fields = ["name", "code", "city"]


class ShiftViewSet(viewsets.ModelViewSet):
    queryset = Shift.objects.all()
    serializer_class = ShiftSerializer
    permission_classes = [ReadOnlyOrHRAdmin]
    filterset_fields = ["is_active", "is_night_shift", "is_default"]
    search_fields = ["name", "code"]


class HolidayViewSet(viewsets.ModelViewSet):
    queryset = Holiday.objects.select_related("location").all()
    serializer_class = HolidaySerializer
    permission_classes = [ReadOnlyOrHRAdmin]
    filterset_fields = ["holiday_type", "location", "is_active"]
    search_fields = ["name", "description"]


class AnnouncementViewSet(viewsets.ModelViewSet):
    queryset = Announcement.objects.select_related("created_by").all()
    serializer_class = AnnouncementSerializer
    permission_classes = [ReadOnlyOrHRAdmin]
    filterset_fields = ["category", "is_pinned"]
    search_fields = ["title", "content"]

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class OrgChartView(views.APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from apps.employees.models import Employee

        employees = list(
            Employee.objects.filter(status__in=["ACTIVE", "PROBATION", "NOTICE_PERIOD"])
            .select_related("department", "designation", "reporting_manager")
            .order_by("first_name", "last_name")
        )
        nodes = {}
        for emp in employees:
            nodes[emp.id] = {
                "id": emp.id,
                "employee_id": emp.employee_id,
                "name": emp.full_name,
                "designation": emp.designation.title if emp.designation else "",
                "department": emp.department.name if emp.department else "",
                "manager_id": emp.reporting_manager_id,
                "children": [],
            }
        roots = []
        for node in nodes.values():
            mgr_id = node["manager_id"]
            if mgr_id and mgr_id in nodes and mgr_id != node["id"]:
                nodes[mgr_id]["children"].append(node)
            else:
                roots.append(node)
        return Response(roots)
