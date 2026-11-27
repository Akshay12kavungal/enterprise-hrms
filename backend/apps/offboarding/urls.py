from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import (
    ExitChecklistItemViewSet,
    ExitInterviewViewSet,
    FullAndFinalSettlementViewSet,
    ResignationViewSet,
)

router = DefaultRouter()
router.register("resignations", ResignationViewSet, basename="resignation")
router.register("checklist", ExitChecklistItemViewSet, basename="exit-checklist")
router.register("exit-interviews", ExitInterviewViewSet, basename="exit-interview")
router.register("settlements", FullAndFinalSettlementViewSet, basename="fnf-settlement")

urlpatterns = [
    path("", include(router.urls)),
]
