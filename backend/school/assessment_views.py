from django.db import transaction
from django.db.models import Q
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.utils import timezone
from .models import Assessment, AssessmentResult, Student
from .extended_models import TeacherAssignment, MarkSubmission
from .assessment_serializers import (
    AssessmentSerializer, AssessmentResultSerializer, BulkMarksItemSerializer,
)
from .tenancy import get_request_membership, get_request_workspace


class AssessmentViewSet(viewsets.ModelViewSet):
    serializer_class = AssessmentSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["title", "school_class__name", "subject__name", "term"]
    ordering_fields = ["assessment_date", "academic_year", "title"]
    ordering = ["-assessment_date", "title"]

    def get_queryset(self):
        membership = get_request_membership(self.request)
        queryset = Assessment.objects.select_related(
            "school_class", "subject", "grading_scale"
        ).prefetch_related("results").filter(school_class__workspace=membership.workspace)
        if membership.role == "TEACHER":
            allowed = Q(pk__in=[])
            for assignment in TeacherAssignment.objects.filter(membership=membership):
                allowed |= Q(school_class=assignment.school_class, subject=assignment.subject)
            queryset = queryset.filter(allowed)
        return queryset

    def _require_admin(self):
        membership = get_request_membership(self.request)
        if membership.role not in {"OWNER", "ADMIN"}:
            raise PermissionDenied("Only school owners and administrators can create, change or delete assessments.")

    def perform_create(self, serializer):
        self._require_admin()
        serializer.save()

    def perform_update(self, serializer):
        self._require_admin()
        serializer.save()

    def perform_destroy(self, instance):
        self._require_admin()
        instance.delete()

    @action(detail=True, methods=["get", "post"], url_path="results")
    def results(self, request, pk=None):
        assessment = self.get_object()
        if request.method == "GET":
            results = assessment.results.select_related("student", "assessment__grading_scale")
            return Response(AssessmentResultSerializer(results, many=True).data)

        membership = get_request_membership(request)
        if membership.role not in {"OWNER", "ADMIN", "TEACHER"}:
            raise PermissionDenied("Your account cannot enter or change learner marks.")
        if membership.role == "TEACHER" and not TeacherAssignment.objects.filter(
            membership=membership, school_class=assessment.school_class,
            subject=assessment.subject
        ).exists():
            raise PermissionDenied("You are not assigned to this class and learning area.")
        submission = getattr(assessment, "mark_submission", None)
        if membership.role == "TEACHER" and submission and submission.status in {
            MarkSubmission.Status.SUBMITTED, MarkSubmission.Status.APPROVED
        }:
            raise PermissionDenied("These marks have been submitted. Ask an administrator to reopen them before making changes.")

        incoming = request.data.get("results", []) if isinstance(request.data, dict) else request.data
        if not isinstance(incoming, list):
            raise ValidationError({"results": "Submit a list of learner marks."})
        serializer = BulkMarksItemSerializer(data=incoming, many=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        student_ids = [item["student"].id for item in serializer.validated_data]
        if len(student_ids) != len(set(student_ids)):
            raise ValidationError({"results": "A learner can appear only once in this submission."})
        workspace = get_request_workspace(request)
        wrong_class = [
            item["student"].id
            for item in serializer.validated_data
            if item["student"].school_class_id != assessment.school_class_id
            or item["student"].workspace_id != workspace.id
        ]
        if wrong_class:
            raise ValidationError({
                "results": "Every learner must belong to the assessment class in this school workspace."
            })
        too_high = [
            item["student"].assessment_number
            for item in serializer.validated_data
            if item["score"] > assessment.maximum_score
        ]
        if too_high:
            raise ValidationError({
                "results": "Scores exceed the assessment maximum for: " + ", ".join(too_high)
            })

        with transaction.atomic():
            for item in serializer.validated_data:
                AssessmentResult.objects.update_or_create(
                    assessment=assessment,
                    student=item["student"],
                    defaults={"score": item["score"]},
                )
        saved = assessment.results.select_related("student", "assessment__grading_scale")
        return Response(
            AssessmentResultSerializer(saved, many=True).data,
            status=status.HTTP_200_OK,
        )
    @action(detail=True, methods=["get", "post"], url_path="submission")
    def submission(self, request, pk=None):
        assessment = self.get_object()
        membership = get_request_membership(request)
        if request.method == "GET":
            submission = getattr(assessment, "mark_submission", None)
            return Response({
                "assessment": assessment.id,
                "status": submission.status if submission else MarkSubmission.Status.DRAFT,
                "submitted_at": submission.submitted_at if submission else None,
                "reviewed_at": submission.reviewed_at if submission else None,
                "administrator_note": submission.administrator_note if submission else "",
                "marks_count": assessment.results.count(),
            })
        if membership.role not in {"OWNER", "ADMIN", "TEACHER"}:
            raise PermissionDenied("Your account cannot submit marks.")
        if membership.role == "TEACHER" and not TeacherAssignment.objects.filter(
            membership=membership, school_class=assessment.school_class,
            subject=assessment.subject
        ).exists():
            raise PermissionDenied("You are not assigned to this class and learning area.")
        if not assessment.results.exists():
            raise ValidationError("Enter and save at least one learner mark before submitting.")
        submission, _ = MarkSubmission.objects.get_or_create(assessment=assessment)
        if submission.status == MarkSubmission.Status.APPROVED:
            raise ValidationError("These marks have already been approved.")
        submission.status = MarkSubmission.Status.SUBMITTED
        submission.submitted_by = request.user
        submission.submitted_at = timezone.now()
        submission.reviewed_by = None
        submission.reviewed_at = None
        submission.administrator_note = ""
        submission.save()
        return Response({"assessment": assessment.id, "status": submission.status,
                         "submitted_at": submission.submitted_at}, status=200)

    @action(detail=True, methods=["post"], url_path="review")
    def review(self, request, pk=None):
        assessment = self.get_object()
        self._require_admin()
        decision = request.data.get("decision")
        if decision not in {"APPROVE", "REOPEN"}:
            raise ValidationError({"decision": "Choose APPROVE or REOPEN."})
        submission, _ = MarkSubmission.objects.get_or_create(assessment=assessment)
        if decision == "APPROVE":
            if submission.status != MarkSubmission.Status.SUBMITTED:
                raise ValidationError("Only submitted marks can be approved.")
            submission.status = MarkSubmission.Status.APPROVED
        else:
            if submission.status not in {MarkSubmission.Status.SUBMITTED, MarkSubmission.Status.APPROVED}:
                raise ValidationError("Only submitted or approved marks can be reopened.")
            submission.status = MarkSubmission.Status.REOPENED
        submission.reviewed_by = request.user
        submission.reviewed_at = timezone.now()
        submission.administrator_note = str(request.data.get("note", "")).strip()
        submission.save()
        return Response({"assessment": assessment.id, "status": submission.status,
                         "administrator_note": submission.administrator_note})

