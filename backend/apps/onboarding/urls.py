from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import OnboardingChecklistViewSet, OnboardingTaskViewSet

router = DefaultRouter()
router.register("checklists", OnboardingChecklistViewSet, basename="onboarding-checklist")
router.register("tasks", OnboardingTaskViewSet, basename="onboarding-task")

urlpatterns = [
    path("", include(router.urls)),
]
