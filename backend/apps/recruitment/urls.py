from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import CandidateViewSet, InterviewViewSet, JobOpeningViewSet, OfferLetterViewSet

router = DefaultRouter()
router.register("jobs", JobOpeningViewSet, basename="job-opening")
router.register("candidates", CandidateViewSet, basename="candidate")
router.register("interviews", InterviewViewSet, basename="interview")
router.register("offers", OfferLetterViewSet, basename="offer-letter")

urlpatterns = [
    path("", include(router.urls)),
]
