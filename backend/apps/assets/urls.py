from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import AssetAssignmentViewSet, AssetMaintenanceViewSet, AssetViewSet

router = DefaultRouter()
router.register("items", AssetViewSet, basename="asset")
router.register("assignments", AssetAssignmentViewSet, basename="asset-assignment")
router.register("maintenance", AssetMaintenanceViewSet, basename="asset-maintenance")

urlpatterns = [
    path("", include(router.urls)),
]
