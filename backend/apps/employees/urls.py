from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import EmployeeViewSet, HRRequestViewSet

router = DefaultRouter()
router.register("requests", HRRequestViewSet, basename="hr-request")
router.register("", EmployeeViewSet, basename="employee")

urlpatterns = [
    path("", include(router.urls)),
]
