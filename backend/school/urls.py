from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import (
    GradingScaleListView, SchoolClassViewSet, StudentViewSet, SubjectViewSet,
    WorkspaceViewSet, SchoolRegistrationView, PasswordResetRequestView, PasswordResetConfirmView,
)
from .assessment_views import AssessmentViewSet
from .academic_calendar import AcademicCalendarView, AcademicYearActivateView, AcademicTermView
from .feature_views import (
    DashboardView, AnalyticsView, StrandsView, SubStrandsView, LearnerProgressView,
    AttendanceView, GuardianView, TeacherAssignmentsView, FinanceView,
    AnnouncementView, ParentPortalView, GuardianInviteView,
    CommunicationQueueView, ClassReportView,
)
from .transcript_views import LearnerTranscriptPDFView, LearnerSubjectCommentsView, LearnerReportRemarksView, AssessmentLearnerCommentsView

router = DefaultRouter()
router.register("classes", SchoolClassViewSet, basename="school-class")
router.register("learners", StudentViewSet, basename="learner")
router.register("subjects", SubjectViewSet, basename="subject")
router.register("assessments", AssessmentViewSet, basename="assessment")
router.register("workspaces", WorkspaceViewSet, basename="workspace")

urlpatterns = [
    path("register-school/", SchoolRegistrationView.as_view(), name="register-school"),
    path("password-reset/", PasswordResetRequestView.as_view(), name="password-reset"),
    path("password-reset/confirm/", PasswordResetConfirmView.as_view(), name="password-reset-confirm"),
    path("grading-scales/", GradingScaleListView.as_view(), name="grading-scale-list"),
    path("academic-calendar/", AcademicCalendarView.as_view(), name="academic-calendar"),
    path("academic-years/<int:year_id>/activate/", AcademicYearActivateView.as_view(), name="academic-year-activate"),
    path("academic-terms/<int:term_id>/", AcademicTermView.as_view(), name="academic-term"),
    path("dashboard/", DashboardView.as_view(), name="dashboard"),
    path("analytics/", AnalyticsView.as_view(), name="analytics"),
    path("strands/", StrandsView.as_view(), name="strands"),
    path("sub-strands/", SubStrandsView.as_view(), name="sub-strands"),
    path("learner-progress/", LearnerProgressView.as_view(), name="learner-progress"),
    path("attendance/", AttendanceView.as_view(), name="attendance"),
    path("guardians/", GuardianView.as_view(), name="guardians"),
    path("guardians/<int:guardian_id>/invite/", GuardianInviteView.as_view(), name="guardian-invite"),
    path("teacher-assignments/", TeacherAssignmentsView.as_view(), name="teacher-assignments"),
    path("finance/accounts/", FinanceView.as_view(), name="finance-accounts"),
    path("announcements/", AnnouncementView.as_view(), name="announcements"),
    path("communications/queue/", CommunicationQueueView.as_view(), name="communication-queue"),
    path("parent-portal/", ParentPortalView.as_view(), name="parent-portal"),
    path("reports/learners/<int:student_id>/", LearnerTranscriptPDFView.as_view(), name="learner-report"),
    path("reports/learners/<int:student_id>/subject-comments/", LearnerSubjectCommentsView.as_view(), name="learner-subject-comments"),
    path("reports/learners/<int:student_id>/remarks/", LearnerReportRemarksView.as_view(), name="learner-report-remarks"),
    path("assessments/<int:assessment_id>/learner-comments/", AssessmentLearnerCommentsView.as_view(), name="assessment-learner-comments"),
    path("reports/classes/<int:class_id>/", ClassReportView.as_view(), name="class-report"),
    path("", include(router.urls)),
]
