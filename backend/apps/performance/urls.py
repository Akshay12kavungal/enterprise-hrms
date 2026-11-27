from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import GoalViewSet, PerformanceCycleViewSet, PerformanceReviewViewSet, PIPViewSet

router = DefaultRouter()
router.register("cycles", PerformanceCycleViewSet, basename="performance-cycle")
router.register("goals", GoalViewSet, basename="goal")
router.register("reviews", PerformanceReviewViewSet, basename="performance-review")
router.register("pips", PIPViewSet, basename="pip")

urlpatterns = [
    path("", include(router.urls)),
]
