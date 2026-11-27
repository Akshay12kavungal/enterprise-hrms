from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import ProjectAssignmentViewSet, ProjectViewSet

router = DefaultRouter()
router.register("items", ProjectViewSet, basename="project")
router.register("assignments", ProjectAssignmentViewSet, basename="project-assignment")

urlpatterns = [
    path("", include(router.urls)),
]
