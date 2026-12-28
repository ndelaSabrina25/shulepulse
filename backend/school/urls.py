from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import (
    GradingScaleListView, SchoolClassViewSet, StudentViewSet, SubjectViewSet,
    SubscriptionPricingView, WorkspaceViewSet,
)
from .assessment_views import AssessmentViewSet

router = DefaultRouter()
router.register("classes", SchoolClassViewSet, basename="school-class")
router.register("learners", StudentViewSet, basename="learner")
router.register("subjects", SubjectViewSet, basename="subject")
router.register("assessments", AssessmentViewSet, basename="assessment")
router.register("workspaces", WorkspaceViewSet, basename="workspace")

urlpatterns = [
    path("subscription-pricing/", SubscriptionPricingView.as_view(), name="subscription-pricing"),
    path("grading-scales/", GradingScaleListView.as_view(), name="grading-scale-list"),
    path("", include(router.urls)),
]
